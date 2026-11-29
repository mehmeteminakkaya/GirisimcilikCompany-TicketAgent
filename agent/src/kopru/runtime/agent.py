"""Ajan: run izleyici, olay okuyucu ve lead denetleyicisi (plan/EK-A, A6–A7).

Olaylar komut değil, "şu lead'e yeniden bak" sinyalidir. ``wake`` her uyanışta sunucudaki
güncel durumu okur, bekleyen işi bulur ve bir kez yapar. Aynı olay iki kez gelse veya
sırası karışsa sonuç değişmez; yan etkiler giden kutusundan deterministik anahtarla çıkar.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Iterable

from ..config import Settings
from ..domain import keys
from ..domain import moves as M
from ..domain.commerce import Commerce
from ..domain.context import LeadContext
from ..domain.decision import (
    SKIP_STAGES,
    can_touch,
    first_channel,
    next_action_text,
    outreach_priority,
    skip_outreach_reason,
    stage_moves_forward,
    target_crm_stage,
    written_channel,
)
from ..kb import KnowledgeBase
from ..llm.understanding import RuleUnderstander
from ..sandbox import normalize
from ..sandbox.client import SandboxClient
from ..sandbox.errors import SandboxError, SandboxUnavailable
from ..textutil import detect_language, fold, redact
from .effects import Effects
from .engine import _BRIEF_WORDS, Engine, Reply, _has_any
from .store import Store

# Kendi çağrılarımızın yan ürünü olan olaylar: lead'i uyandırmaya gerek yok.
_SELF_EVENTS = frozenset({
    "quote.created", "ticket_hold.created", "ticket_hold.released", "message.queued", "message.delivered",
    "simulation.started", "simulation.turn", "simulation.completed", "order.pending_approval", "order.cancelled",
    "eligibility.requested", "matchmaking.requested",
})
_APPROVAL_EVENTS = ("customer.approval_recorded", "customer.approved")


class Agent:
    def __init__(self, client: SandboxClient, store: Store, settings: Settings, *, understander: Any | None = None,
                 writer: Any | None = None) -> None:
        self.client, self.store, self.settings = client, store, settings
        self.effects = Effects(store)
        self.kb = KnowledgeBase()
        self.run: dict[str, Any] = {}
        self.run_key = "unset"
        self.cursor: str | None = None
        self._local_epoch = 0
        self._kb_stale = False
        self._targets: dict[str, str | None] = {}
        self._retry: dict[str, int] = {}  # uyanışı sandbox hatasıyla yarım kalan lead'ler ve deneme sayıları
        self._retry_events: dict[str, list[dict[str, Any]]] = {}  # o uyanışların işlenemeyen olayları
        self._drop_cursor = False
        self._locks: dict[str, asyncio.Lock] = {}
        self.commerce = Commerce(client, self.effects, lambda: self.kb, lambda: self.run_key, self.today)
        self.engine = Engine(kb=lambda: self.kb, commerce=self.commerce, store=store, settings=settings,
                             understander=understander, writer=writer)
        client.on_business_version_change = self._on_business_version

    # ------------------------------------------------------------------ run, saat, bilgi bankası

    def _on_business_version(self, old: str | None, new: str) -> None:
        self._kb_stale = True
        self.store.trace("business_version", None, {"old": old, "new": new})

    async def sync_run(self) -> bool:
        """Aktif run'ı okur. Run değiştiyse veya sıfırlandıysa yerel durum yeni ad alanında başlar."""
        run = await self.client.run_current()
        # Sıfırlama sayacı yoksa run'ın oluşturulma zamanı ayırt edici olarak kullanılır.
        stamp = "".join(c for c in str(run.get("created_at") or "") if c.isdigit())[:14]
        key = f"{run.get('run_id')}#{run.get('reset_count', self._local_epoch)}" + (f"#{stamp}" if stamp else "")
        self.run = run
        if key == self.run_key:
            return False
        self.run_key = key
        self.store.set_run(key)
        self.cursor = None if self._drop_cursor else self.store.get_meta("cursor")
        if self._drop_cursor:
            self.store.set_meta("cursor", None)
            self._drop_cursor = False
        self.kb = await KnowledgeBase.load(self.client)
        self._kb_stale = False
        self._targets.clear()
        self.store.trace("run", None, {"run_key": key, "kind": run.get("kind")})
        return True

    def today(self) -> str:
        """Run saatine göre etkinlik saat dilimindeki gün. Run saati okunamazsa gerçek saat kullanılır."""
        clock = self.run.get("clock")
        now = clock.get("now") if isinstance(clock, dict) else clock
        return self.kb.day(str(now or self.run.get("as_of") or datetime.now(timezone.utc).isoformat()))

    async def _refresh_kb(self) -> None:
        if self._kb_stale:
            self.kb = await KnowledgeBase.load(self.client)
            self._kb_stale = False

    # ------------------------------------------------------------------ bağlam kaydı

    async def load_ctx(self, lead_id: str) -> LeadContext:
        resp = await self.client.lead(lead_id)
        data = self.store.load_ctx(lead_id)
        ctx = LeadContext.from_dict(data) if data else LeadContext(lead_id=lead_id)
        ctx.refresh_from_lead(resp.data, resp.etag)
        return ctx

    def save_ctx(self, ctx: LeadContext) -> None:
        self.store.save_ctx(ctx.lead_id, ctx.to_dict())

    def _lock(self, lead_id: str) -> asyncio.Lock:
        return self._locks.setdefault(lead_id, asyncio.Lock())

    # ------------------------------------------------------------------ giriş noktaları

    async def run_lead(self, lead_id: str, *, scenario_id: str | None = None) -> LeadContext:
        """Hedefli mod: tek lead için yolculuğu başlatır ve sakinleşene kadar sürdürür."""
        await self.sync_run()
        self._targets[lead_id] = scenario_id
        # Geçici bir sandbox hatası koşuyu çökertmez: lead yeniden denenmek üzere sıraya alınır.
        await self._wake_many([(lead_id, ())])
        await self.run_until_idle()
        return await self.load_ctx(lead_id)

    async def recover(self) -> int:
        """Yeniden başlatma sonrası: bilinen her lead'e yeniden bakar.

        Çökmeden önce okunmuş ama işlenmesi yarım kalmış olaylar olabilir. Karar her zaman
        sunucudaki güncel duruma göre verildiği için, tüm lead'leri bir kez uyandırmak
        yarım kalan işi tamamlar; yan etkiler giden kutusu sayesinde tekrarlanmaz.
        """
        await self.sync_run()
        lead_ids = self.store.lead_ids()
        for lead_id in lead_ids:
            self._targets.setdefault(lead_id, None)
        await self._wake_many([(lead_id, ()) for lead_id in lead_ids])
        await self.run_until_idle()
        return len(lead_ids)

    async def run_all(self) -> dict[str, Any]:
        """Otomatik mod: uygun tüm lead'lere öncelik sırasıyla ulaşır."""
        await self.sync_run()
        report: dict[str, Any] = {"started": [], "skipped": {}}
        eligible: list[str] = []
        for lead in sorted(await self.client.leads(), key=outreach_priority):
            reason = skip_outreach_reason(lead)
            if reason:
                report["skipped"][lead["lead_id"]] = reason
                self.store.trace("skip", lead["lead_id"], {"reason": reason})
            else:
                eligible.append(lead["lead_id"])
        # Lead'ler ``max_parallel_leads`` kadar eşzamanlı işlenir. Her lead'in kendi kilidi ve kendi bağlamı
        # vardır; yan etkiler lead'e özgü anahtarlarla tekilleştirildiği için sıra sonucu değiştirmez.
        width = max(1, self.settings.max_parallel_leads)
        for start in range(0, len(eligible), width):
            batch = eligible[start:start + width]
            for lead_id in batch:
                self._targets[lead_id] = None
            await self._wake_many((lead_id, ()) for lead_id in batch)
            await self.run_until_idle()
            report["started"] += batch
        return report

    async def _wake_many(self, items: Iterable[tuple[str, Iterable[dict[str, Any]]]]) -> None:
        """Birden çok lead'i sınırlı eşzamanlılıkla uyandırır. Bir lead'deki sandbox hatası (geçici kesinti,
        beklenmeyen hata kodu) diğer lead'leri ve koşuyu durdurmaz: iz kaydına yazılır ve o lead birkaç kez
        yeniden denenmek üzere sıraya alınır. Sandbox dışı hatalar (program hatası, süreç ölümü) yine fırlatılır."""
        gate = asyncio.Semaphore(max(1, self.settings.max_parallel_leads))
        pairs = [(lead_id, list(events)) for lead_id, events in items]

        async def one(lead_id: str, events: Iterable[dict[str, Any]]) -> None:
            async with gate:
                await self.wake(lead_id, events)

        results = await asyncio.gather(*(one(lead_id, events) for lead_id, events in pairs), return_exceptions=True)
        fatal: BaseException | None = None
        for (lead_id, events), result in zip(pairs, results):
            if isinstance(result, (SandboxError, SandboxUnavailable)):
                self._retry[lead_id] = self._retry.get(lead_id, 0) + 1
                # Yarım kalan uyanışın olayları saklanır: onay ya da sipariş olayı yeniden denemede kaybolmaz.
                kept = self._retry_events.setdefault(lead_id, [])
                seen = {e.get("event_id") for e in kept}
                kept.extend(e for e in events if e.get("event_id") not in seen)
                self.store.trace("wake_failed", lead_id, {"error": str(result)[:200], "attempt": self._retry[lead_id]})
            elif isinstance(result, BaseException):
                fatal = fatal or result
            else:
                self._retry.pop(lead_id, None)
                self._retry_events.pop(lead_id, None)
        if fatal:
            raise fatal

    async def run_until_idle(self, max_rounds: int = 80) -> int:
        """Olayları okur ve ilgili lead'leri uyandırır; yeni olay kalmayınca durur."""
        rounds = idle = 0
        while rounds < max_rounds and idle < self.settings.idle_polls:
            if rounds and self.settings.poll_seconds > 0:
                await asyncio.sleep(self.settings.poll_seconds)
            rounds += 1
            await self.sync_run()
            try:
                page = await self.client.events(after=self.cursor)
            except SandboxError as err:
                if err.code != "BAD_REQUEST":
                    raise
                # Cursor geçersiz: run sıfırlanmış olabilir. Temiz bir ad alanında baştan başla. Run anahtarı
                # değişmese bile kayıtlı imleç atılır; yoksa aynı geçersiz imleç geri yüklenir ve döngü boşa döner.
                self._local_epoch += 1
                self.run_key, self.cursor = "unset", None
                self._drop_cursor = True
                continue
            fresh = [e for e in page.get("data", []) if self.store.mark_event(e)]
            self.cursor = page.get("next_cursor") or self.cursor  # olay yokken imleç boş gelir
            self.store.set_meta("cursor", self.cursor)
            by_lead: dict[str, list[dict[str, Any]]] = {}
            for event in sorted(fresh, key=lambda e: e.get("sequence", 0)):
                if event.get("lead_id"):
                    by_lead.setdefault(event["lead_id"], []).append(event)
            waking = {lead_id: events for lead_id, events in by_lead.items() if any(self._wakes(e) for e in events)}
            if self.settings.mode == "targeted":
                # Hedefli modda yalnızca bu koşunun müşterileri işlenir. Aynı run'da başka bir süreç (ya da ekip
                # arkadaşı) çalışıyorsa onun müşterilerinin olaylarına karışılmaz: aksi halde iki ajan aynı sesli
                # oturuma tur gönderir (gerçek sandbox, 29 Kasım: IDEMPOTENCY_CONFLICT ve yarım kalan görüşmeler).
                waking = {k: v for k, v in waking.items() if k in self._targets or self.store.load_ctx(k)}
            # Önceki turda sandbox hatasıyla yarım kalan lead'ler (en çok üç deneme) yeniden uyandırılır.
            retrying = [lead_id for lead_id, n in self._retry.items() if n <= 3 and lead_id not in waking]
            await self._wake_many(
                [(lead_id, self._retry_events.get(lead_id, []) + events) for lead_id, events in waking.items()]
                + [(lead_id, list(self._retry_events.get(lead_id, []))) for lead_id in retrying])
            idle = idle + 1 if not fresh and not page.get("has_more") and not retrying else 0
        return rounds

    def _wakes(self, event: dict[str, Any]) -> bool:
        kind = event.get("event_type", "")
        if kind in _SELF_EVENTS:
            return False
        if kind == "lead.updated":
            return "permissions" in event  # kendi PATCH'imizin yankısı için uyanmaya gerek yok
        if kind == "persona.selected":
            if self.settings.mode == "triggered":
                self._targets.setdefault(event["lead_id"], None)
            return self.settings.mode == "triggered"
        return True

    # ------------------------------------------------------------------ mutabakat

    async def wake(self, lead_id: str, events: Iterable[dict[str, Any]] = ()) -> None:
        async with self._lock(lead_id):
            await self._refresh_kb()
            before = dict((self.store.load_ctx(lead_id) or {}).get("permissions", {}))
            ctx = await self.load_ctx(lead_id)
            if ctx.permissions_unknown:
                # İzin okunamadı (geçici arıza). Bu uyanış hiçbir şey yapmadan ve HİÇBİR ŞEY KAYDETMEDEN bırakılır:
                # kanal bastırılmaz, gelen mesaj "görüldü" sayılmaz, CRM'e opt-out yazılmaz. Çağıran taraf bu
                # lead'i olaylarıyla birlikte yeniden dener; izin okunabildiğinde iş kaldığı yerden sürer.
                raise SandboxUnavailable("izin bilgisi okunamadı; uyanış ertelendi")
            order_done = eligibility_result = None
            failed: list[dict[str, Any]] = []
            for event in events:
                kind = event.get("event_type", "")
                if kind in _APPROVAL_EVENTS and ctx.quote and event.get("quote_id") == ctx.quote.get("quote_id"):
                    ctx.approval_id = event.get("approval_id")
                    ctx.approved_quote = event.get("quote_id")
                elif kind in ("eligibility.approved", "eligibility.rejected") and ctx.eligibility:
                    ctx.eligibility["state"] = eligibility_result = kind.split(".", 1)[1]
                elif kind == "ticket_hold.expired" and ctx.hold and ctx.hold.get("hold_id") == event.get("hold_id"):
                    ctx.hold = {**ctx.hold, "state": "expired"}
                    ctx.hold_gen += 1
                    ctx.clear_pending("order_confirm")
                elif kind == "order.confirmed_mock" and ctx.order and ctx.order.get("state") == "pending_approval":
                    ctx.order = {**ctx.order, "state": "confirmed_mock"}
                    order_done = True
                elif kind in ("message.failed", "message.bounced"):
                    failed.append(event)

            # Sunucuda kapanan izinler: yerelde de bastır ve bekleyen işleri iptal et.
            lost = [c for c in ("voice", "whatsapp", "email") if before.get(c) and not ctx.permissions.get(c)]
            all_out = bool(ctx.permissions.get("opted_out_all")) and not before.get("opted_out_all", False) and bool(before)
            for channel in lost:
                ctx.suppress(channel, "server_opt_out")
            if all_out or lost:
                await self._do_after(ctx, {"do": "opt_out", "scope": "all" if all_out else ",".join(lost)}, "")
            if "all" in ctx.suppressed:
                ctx.not_interested = ctx.not_interested or bool(ctx.transcript)
                self.store.cancel_timers(lead_id)
                await self.commerce.release_hold(ctx)
                await self._sync_crm(ctx)
                self.save_ctx(ctx)
                return

            if ctx.active_sim:
                await self._resume_voice(ctx)
            for channel in ("whatsapp", "email"):
                await self._handle_inbound(ctx, channel)
            for event in failed:
                await self._fallback_delivery(ctx, event)
            await self._settle_approved(ctx)
            if order_done:
                used = await self._notify(ctx, [(M.ORDER_RESULT, {})], "siparis", (ctx.order or {}).get("order_id"))
                if used != "email" and ctx.channel_open("email"):  # bildirim e-postayla gittiyse ikinci e-posta atılmaz
                    await self._email(ctx, "receipt")
            elif eligibility_result and not ctx.order and (ctx.eligibility or {}).get("tier_id") == ctx.tier_id \
                    and ctx.tier_id not in ctx.blocked_tiers and not ctx.no_followup and not ctx.suppressed \
                    and (ctx.hold or {}).get("state") == "active":
                # Sonuç yalnızca satın almanın ortasındaki (yeri ayrılmış) müşteriye bildirilir; değerlendirmeyi
                # hiç duymamış birine "başvurunuz onaylandı" diye yazılmaz.
                # Reddedilen ya da bırakılan bilet için, yazılı takip istemeyen ya da herhangi bir kanalı kapatmış
                # müşteriye sonuç bildirimi gönderilmez.
                await self._notify(ctx, [(M.ELIGIBILITY, {"phase": eligibility_result})], "uygunluk",
                                   (ctx.eligibility or {}).get("request_id"))
            elif eligibility_result == "rejected" and (ctx.order or {}).get("state") == "pending_approval" \
                    and not ctx.suppressed:
                # Müşteriye "sonucu size bildireceğim" denmişti: onay bekleyen siparişte ret de bildirilir.
                await self._notify(ctx, [(M.ELIGIBILITY, {"phase": "rejected"})], "uygunluk-ret",
                                   (ctx.eligibility or {}).get("request_id"))
            if self._should_start(ctx):
                await self.start_outreach(ctx, scenario_id=self._targets.get(lead_id))
            await self._sync_crm(ctx)
            self.save_ctx(ctx)

    async def _settle_approved(self, ctx: LeadContext) -> None:
        """Sunucu müşterinin onayını bu quote için kaydetmiş ama sipariş henüz yoksa siparişi tamamlar.

        Onay bir müşteri mesajıyla birlikte ya da ondan sonra gelebilir; mesaja verilen yanıt siparişi
        açmadıysa (örneğin müşteri onaydan sonra yalnızca vedalaştıysa) iş burada bitirilir."""
        quote_id = (ctx.quote or {}).get("quote_id")
        if ctx.order or not quote_id or ctx.approved_quote != quote_id or not ctx.selling:
            return
        if self.kb.requires_approval(ctx.tier_id) and not ctx.eligibility:
            await self.commerce.request_eligibility(ctx, note="Müşteri onay verdi; uygunluk değerlendirmesi istendi.")
        held = await self.commerce.ensure_hold(ctx)
        if not held.ok or held.kind != "hold" or (ctx.quote or {}).get("quote_id") != quote_id:
            return  # yer ayrılamadı ya da teklif değişti: onay yeni teklif için geçerli değil
        out = await self.commerce.confirm(ctx)
        if not (out.ok and ctx.order):
            return
        used = await self._notify(ctx, [(M.ORDER_RESULT, {})], "siparis", ctx.order.get("order_id"))
        if used != "email" and ctx.order.get("state") == "confirmed_mock" and ctx.channel_open("email"):
            await self._email(ctx, "receipt")

    def _should_start(self, ctx: LeadContext) -> bool:
        if ctx.outreach_started or not ctx.selling or first_channel(ctx) is None:
            return False
        if ctx.lead_id in self._targets:
            return True  # açıkça hedeflenen lead; izin kontrolü yine de geçerli
        return self.settings.mode == "autopilot" and ctx.crm_stage not in SKIP_STAGES

    async def _may_contact(self, ctx: LeadContext, channel: str, *, transactional: bool = False) -> bool:
        """Her temastan hemen önce: taze izin okuması, yerel bastırma ve dokunuş sınırı (plan/EK-A, F6)."""
        resp = await self.client.lead(ctx.lead_id)
        ctx.refresh_from_lead(resp.data, resp.etag)
        if not ctx.channel_open(channel):
            self.store.trace("contact_skipped", ctx.lead_id, {"channel": channel, "why": "izin yok veya bastırılmış"})
            return False
        if not transactional and not can_touch(ctx, channel, self.settings):
            self.store.trace("contact_skipped", ctx.lead_id, {"channel": channel, "why": "dokunuş sınırı"})
            return False
        return True

    # ------------------------------------------------------------------ ilk temas ve ses

    async def start_outreach(self, ctx: LeadContext, *, scenario_id: str | None = None) -> None:
        channel = first_channel(ctx)
        if channel is None:
            return
        if channel == "voice":
            if await self._voice_call(ctx, scenario_id):
                return
            channel = written_channel(ctx)  # ses başlatılamadı: yazılı kanala geç
            if channel is None:
                return
        reply = self.engine.opening(ctx, channel)
        await self._send(ctx, channel, reply, keys.proactive_key(self.run_key, ctx.lead_id, channel, "acilis", 0))

    async def _voice_call(self, ctx: LeadContext, scenario_id: str | None) -> bool:
        if not await self._may_contact(ctx, "voice"):
            return False
        key = keys.sim_start_key(self.run_key, ctx.lead_id, ctx.sim_count)
        try:
            sim = await self.effects.run(
                key, ctx.lead_id, "sim_start", {"scenario_id": scenario_id},
                lambda p: self.client.start_simulation(ctx.lead_id, key=key, scenario_id=p["scenario_id"]),
            )
        except SandboxError as err:
            if err.is_consent:
                ctx.suppress("voice", f"server_{err.code}")
                return False
            if err.code == "SIMULATION_ALREADY_ACTIVE":
                active = [s for s in await self.client.simulations(lead_id=ctx.lead_id) if s.get("state") == "in_progress"]
                if active:
                    ctx.active_sim = {"simulation_id": active[0]["simulation_id"], "agent_turns": 0}
                    await self._resume_voice(ctx)
                    return True
            self.store.trace("voice_failed", ctx.lead_id, {"code": err.code, "scenario_id": scenario_id})
            if scenario_id and err.code in ("PERSONA_NOT_FOUND", "SCENARIO_NOT_FOUND"):
                return await self._voice_call(ctx, None)  # senaryo kimliği olmadan bir kez daha denenir
            return False
        except SandboxUnavailable:
            return False
        ctx.sim_count += 1
        ctx.active_sim = {"simulation_id": sim["simulation_id"], "agent_turns": 0}
        first = redact((sim.get("next") or {}).get("text", ""))
        if first:
            ctx.add_turn("voice", "customer", first)
            ctx.language = detect_language(first, ctx.language)  # müşterinin açtığı dille karşıla
        self.save_ctx(ctx)
        # "Efendim, buyrun?" bir soru değildir; yalnızca bilinen bir konu (fiyat, indirim vb.) soruluyorsa yanıtlanır.
        # Canlı koşu (29 Kasım): müşteri açılışta "kısa tutabilir miyiz", "WhatsApp'tan yazar mısınız", "ekibimle
        # konuşmam gerek" gibi bir istek ya da bilgi verdiğinde "kötü bir zaman mı?" diye sormak onu yok saymaktı;
        # müşteri aynı isteği yinelemek zorunda kalıyordu. Somut bir içerik varsa ilk turda o yanıtlanır.
        fu = RuleUnderstander().understand(first, channel="voice", pending=None, default_lang=ctx.language)
        folded = fold(first)
        asks = bool(fu.questions or fu.objections or fu.wants_channel or fu.slots or fu.busy
                    or fu.purchase not in ("none", None) or _has_any(folded, _BRIEF_WORDS)
                    or ("?" in first and len(first.strip()) > 25))
        opening = self.engine.opening(ctx, "voice", ask_time=not asks)
        if asks and opening.text:
            # Müşteri telefonu bir soruyla açtı: selamın ardından aynı turda sorusu yanıtlanır.
            ctx.transcript[:] = [t for t in ctx.transcript if not (t["speaker"] == "customer" and t["text"] == first)]
            self.engine.greeted_now.add(ctx.lead_id)  # aynı turda selam verildi: kimlik cümlesi yinelenmez
            try:
                answer = await self.engine.handle(ctx, "voice", first)  # müşterinin sözünü kayda kendisi ekler
            finally:
                self.engine.greeted_now.discard(ctx.lead_id)
            if answer.text and len(opening.text) + len(answer.text) < 470:
                answer.text = f"{opening.text} {answer.text}"
                opening = answer
            elif answer.text:
                answer.after = opening.after + answer.after
                opening = answer  # ikisi birlikte çok uzun: yanıt öncelikli (kimlik beyanı yanıtın başına eklenir)
                short = len(opening.text) <= 380 or not self.engine.has_identity(ctx, opening.text)
                opening.text = f"{self.engine.identity(ctx)} {opening.text}" if short else opening.text
        await self._voice_loop(ctx, opening)
        return True

    async def _resume_voice(self, ctx: LeadContext) -> None:
        """Yarım kalmış oturum: sunucudaki durumu oku; sürüyorsa devam et, bitmişse görüşme sonrası adımları çalıştır."""
        sim_id = (ctx.active_sim or {}).get("simulation_id")
        try:
            sim = await self.client.simulation(sim_id)
        except (SandboxError, SandboxUnavailable):
            ctx.active_sim = None
            return
        turns = sim.get("turns") or []
        if sim.get("state") != "in_progress" or not turns or turns[-1].get("speaker") != "customer":
            await self._end_call(ctx, sim_id, sim.get("disposition"), [], ended=sim.get("state") != "in_progress")
            return
        # Tur sayacı sunucudaki dökümden alınır: çökme anında gönderilmiş bir tur iki kez sayılmaz.
        ctx.active_sim["agent_turns"] = sum(1 for t in turns if t.get("speaker") == "agent")  # type: ignore[index]
        if ctx.active_sim["agent_turns"] == 0 and not ctx.greeted.get("voice"):  # type: ignore[index]
            reply = self.engine.opening(ctx, "voice")
        else:
            reply = await self.engine.handle(ctx, "voice", turns[-1].get("text", ""))
        await self._voice_loop(ctx, reply)

    async def _voice_loop(self, ctx: LeadContext, reply: Reply) -> None:
        sim_id = ctx.active_sim["simulation_id"]  # type: ignore[index]
        after: list[dict[str, Any]] = []
        disposition: str | None = None
        while True:
            after += reply.after
            if not reply.text:
                disposition = reply.disposition
                break
            k = ctx.active_sim["agent_turns"]  # type: ignore[index]
            key = keys.turn_key(sim_id, k)
            try:
                result = await self.effects.run(
                    key, ctx.lead_id, "turn", {"text": reply.text},
                    lambda p, key=key: self.client.simulation_turn(sim_id, p["text"], key=key),
                )
            except SandboxError as err:
                self.store.trace("voice_turn_failed", ctx.lead_id, {"code": err.code})
                break
            except SandboxUnavailable:
                break
            ctx.active_sim["agent_turns"] = k + 1  # type: ignore[index]
            self.save_ctx(ctx)
            if reply.end:
                disposition = reply.disposition
                self._hear_last_words(ctx, (result.get("next") or {}).get("text", ""), after)
                break
            customer_text = (result.get("next") or {}).get("text", "")
            if k + 2 >= self.settings.voice_max_agent_turns:
                # Tur bütçesi doldu. Müşterinin bu son sözü yanıtlanmayacak ama opt-out ya da "bir şey
                # göndermeyin" içeriyorsa kapanış cümlesinden ve görüşme sonrası adımlardan ÖNCE uygulanır.
                self._hear_last_words(ctx, customer_text, after)
                reply = self.engine.wrap_up(ctx, "voice")
            else:
                reply = await self.engine.handle(ctx, "voice", customer_text)
        await self._end_call(ctx, sim_id, disposition, after)

    def _hear_last_words(self, ctx: LeadContext, text: str, after: list[dict[str, Any]]) -> None:
        """Ajan görüşmeyi kapatırken müşterinin söylediği son söz. Yanıt verilmez, ama "bir şey göndermeyin" ya da
        "beni aramayın" gibi bir istek içeriyorsa görüşme sonrası adımlardan ÖNCE uygulanır."""
        text = redact(text or "")
        if not text.strip():
            return
        ctx.add_turn("voice", "customer", text)
        u = RuleUnderstander().understand(text, channel="voice", pending=None, default_lang=ctx.language)
        if u.opt_out:
            ctx.suppress(u.opt_out, "customer_opt_out")
            if u.opt_out == "all":
                ctx.not_interested = True
            after.append({"do": "opt_out", "scope": u.opt_out})
        if u.declines_followup or u.opt_out:
            ctx.no_followup = True
        self.store.trace("last_words", ctx.lead_id, {"text": text, "opt_out": u.opt_out, "no_followup": ctx.no_followup})

    async def _end_call(
        self, ctx: LeadContext, sim_id: str, disposition: str | None, after: list[dict[str, Any]], *, ended: bool = False
    ) -> None:
        disposition = disposition or ("completed" if ctx.order else "follow_up_requested")
        if not ended:
            try:
                await self.effects.run(
                    keys.sim_end_key(sim_id), ctx.lead_id, "sim_end", {"disposition": disposition},
                    lambda p: self.client.end_simulation(sim_id, p["disposition"], key=keys.sim_end_key(sim_id)),
                )
            except (SandboxError, SandboxUnavailable) as err:
                self.store.trace("voice_end_failed", ctx.lead_id, {"error": str(err)})
        turns = (ctx.active_sim or {}).get("agent_turns", 0)
        ctx.active_sim = None
        ctx.touches["voice"] = 0  # görüşme tek dokunuştur ve müşteri yanıt vermiştir
        ctx.set_pending("voice", None)
        summary = f"Sesli görüşme ({turns} ajan turu). Sonuç: {disposition}.\n{ctx.capsule(self.kb.tier_name(ctx.tier_id))}"
        await self._activity(ctx, "call_summary", sim_id, summary)
        for item in after:
            await self._do_after(ctx, item, "voice")
        # Yazılı takip: yalnızca satış sürüyorsa veya tamamlandıysa; ret, devir ve geri aramada mesaj yok.
        # Müşteri yazılı bir şey istemediğini söylediyse (sipariş bildirimi dışında) hiçbir şey gönderilmez.
        if disposition in ("follow_up_requested", "completed") and (ctx.selling or ctx.order) \
                and not (ctx.no_followup and not ctx.order):
            target = ctx.preferred_channel if ctx.preferred_channel in ("whatsapp", "email") else None
            target = target if target and ctx.channel_open(target) else written_channel(ctx)
            if target == "whatsapp":
                await self._send(ctx, "whatsapp", self.engine.recap(ctx, "whatsapp"),
                                 keys.proactive_key(self.run_key, ctx.lead_id, "whatsapp", "ozet", sim_id),
                                 transactional=bool(ctx.order))
            elif target == "email" and not ctx.order:
                await self._email(ctx, "proposal")
                # Müşteri e-postayı seçti; kısa WhatsApp özeti yine de gider (izin varsa) ki görüşme iki yazılı
                # kanalda da izlenebilsin. Tek mesajdır, yanıt gelmezse tekrarlanmaz.
                if ctx.channel_open("whatsapp"):
                    await self._send(ctx, "whatsapp", self.engine.recap(ctx, "whatsapp"),
                                     keys.proactive_key(self.run_key, ctx.lead_id, "whatsapp", "ozet", sim_id))
        await self._sync_crm(ctx)
        self.save_ctx(ctx)

    # ------------------------------------------------------------------ yazılı kanallar

    async def _handle_inbound(self, ctx: LeadContext, channel: str) -> None:
        messages = await self.client.messages(lead_id=ctx.lead_id, channel=channel)
        # Sözleşmeye göre liste eskiden yeniye gelir; zaman damgasıyla kararlı sıralama bunu güvenceye alır.
        messages = sorted(messages, key=lambda m: str(m.get("created_at") or ""))
        inbound = [m for m in messages if m.get("direction") == "inbound"]
        ids = [m["message_id"] for m in inbound]
        seen = ctx.last_inbound.get(channel)
        new = inbound[ids.index(seen) + 1:] if seen in ids else inbound
        if not new:
            return
        last_id = new[-1]["message_id"]
        if new[-1].get("thread_id"):
            ctx.threads[channel] = new[-1]["thread_id"]
        if not ctx.channel_open(channel):
            ctx.last_inbound[channel] = last_id  # kanal kapalı: yanıt verilmez
            return
        before = self._progress(ctx)
        reply = await self.engine.handle(ctx, channel, "\n".join(m.get("text", "") for m in new))
        ctx.last_inbound[channel] = last_id
        # Yanıt sınırı: müşteri yazdıkça sonsuza dek yanıt verilmez. Satışta ilerleme varsa sayaç sıfırlanır;
        # yoksa sınırda konu bir kez ekibe bağlanır, sonrasında yalnızca ilerleme getiren ya da onay bekleyen
        # mesajlara yanıt gider. Opt-out ve satın alma her durumda işlenir (yukarıdaki handle çağrısı).
        count, cap = ctx.replies.get(channel, 0), self.settings.max_replies_without_progress
        if self._progress(ctx) != before:
            ctx.replies[channel] = 0
        elif count < cap:
            ctx.replies[channel] = count + 1
        elif (ctx.pending(channel) or {}).get("type") != "check":
            ctx.replies[channel] = count + 1
            if count > cap:
                self.store.trace("REPLY_CAP", ctx.lead_id, {"channel": channel, "count": count})
                return
            reply = self.engine.notify(ctx, channel, [(M.CLOSE, {"kind": "stuck"})])
            reply.after = [{"do": "followup_task", "summary": (
                f"Müşteri {channel} kanalında {cap} yanıttan sonra da yazmayı sürdürdü; satışta ilerleme yok. "
                "Ajan bu kanalda yanıt vermeyi bıraktı, bir ekip üyesi dönüş yapmalı.")}]
        await self._send(ctx, channel, reply, keys.reply_key(self.run_key, ctx.lead_id, channel, last_id))
        for item in reply.after:
            await self._do_after(ctx, item, channel)

    @staticmethod
    def _progress(ctx: LeadContext) -> tuple[Any, ...]:
        """Satışta ilerlemenin izi: yer ayırma, sipariş ve izin durumu."""
        return ((ctx.hold or {}).get("hold_id"), (ctx.order or {}).get("order_id"), (ctx.order or {}).get("state"),
                tuple(sorted(ctx.suppressed)), ctx.no_followup, ctx.not_interested, ctx.handoff)

    async def _send(self, ctx: LeadContext, channel: str, reply: Reply, key: str, *, transactional: bool = False) -> bool:
        if not reply.text:
            return False
        if not await self._may_contact(ctx, channel, transactional=transactional):
            ctx.touches[channel] = max(0, ctx.touches.get(channel, 1) - 1)
            return False
        subject = reply.subject
        if channel == "email" and not subject:
            # Yazışma içi yanıt önceki konuyu korur; ilk e-postada konu etkinliğin adıdır.
            subject = f"Re: {ctx.email_subject}" if ctx.email_subject else self.kb.event_name
        payload = {"text": reply.text, "subject": subject, "thread_id": ctx.threads.get(channel),
                   "in_reply_to": ctx.last_inbound.get(channel)}

        async def call(p: dict[str, Any]) -> Any:
            return await self.client.send_message(ctx.lead_id, channel, p["text"], key=key, subject=p["subject"],
                                                  thread_id=p["thread_id"], in_reply_to=p["in_reply_to"])

        try:
            try:
                message = await self.effects.run(key, ctx.lead_id, f"msg_{channel}", payload, call)
            except SandboxError as err:
                if err.code != "THREAD_NOT_FOUND":
                    raise
                payload.update(thread_id=None, in_reply_to=None)
                message = await self.effects.run(key, ctx.lead_id, f"msg_{channel}", payload, call)
        except SandboxError as err:
            if err.is_consent:
                ctx.suppress(channel, f"server_{err.code}")
                self.store.trace("BLOCKED_BY_SERVER", ctx.lead_id, {"channel": channel, "code": err.code})
                return False
            raise
        except SandboxUnavailable:
            return False
        ctx.threads[channel] = message.get("thread_id") or ctx.threads.get(channel, "")
        ctx.last_outbound[channel] = message.get("message_id", "")
        if channel == "email" and subject:
            ctx.email_subject = subject.removeprefix("Re: ")
        return True

    async def _email(self, ctx: LeadContext, kind: str) -> bool:
        if not ctx.channel_open("email"):
            return False
        reply = self.engine.email(ctx, kind)
        ref = (ctx.order or {}).get("order_id") if kind == "receipt" else (ctx.quote or {}).get("quote_id", "genel")
        key = keys.proactive_key(self.run_key, ctx.lead_id, "email", kind, ref)
        return await self._send(ctx, "email", reply, key, transactional=kind == "receipt")

    async def _notify(self, ctx: LeadContext, parts: list[tuple[str, dict]], purpose: str, ref: Any) -> str | None:
        """Olay kaynaklı bildirimi son kullanılan yazılı kanaldan gönderir; kullanılan kanalı döndürür."""
        used = [c for c in reversed(ctx.channels_used()) if c in ("whatsapp", "email") and ctx.channel_open(c)]
        channel = used[0] if used else written_channel(ctx)
        if channel is None:
            return None
        reply = self.engine.notify(ctx, channel, parts)
        sent = await self._send(ctx, channel, reply, keys.proactive_key(self.run_key, ctx.lead_id, channel, purpose, ref),
                                transactional=True)
        return channel if sent else None

    async def _fallback_delivery(self, ctx: LeadContext, event: dict[str, Any]) -> None:
        """Teslim edilemeyen mesaj: aynı içerik bir kez başka izinli kanala gider; aynı kanala tekrar gitmez."""
        failed_channel, message_id = event.get("channel"), event.get("message_id")
        other = "email" if failed_channel == "whatsapp" else "whatsapp"
        if not ctx.channel_open(other):
            return
        text = None
        for row in self.store.outbox_rows(status="done", lead_id=ctx.lead_id):
            if json.loads(row["response"] or "{}").get("message_id") == message_id:
                text = json.loads(row["payload"]).get("text")
        if not text:
            return
        subject = None
        if other == "email":
            subject = "Global Connect information" if ctx.language == "en" else "Global Connect bilgilendirme"
        ctx.touches[other] = ctx.touches.get(other, 0) + 1
        ctx.add_turn(other, "agent", text)
        ctx.greeted[other] = True  # bu kanaldaki ilk mesaj budur; sonraki yanıt "ilk mesaj" sayılmaz
        await self._send(ctx, other, Reply(text=text, subject=subject),
                         keys.proactive_key(self.run_key, ctx.lead_id, other, "yedek", message_id))

    # ------------------------------------------------------------------ CRM ve yan işler

    async def _do_after(self, ctx: LeadContext, item: dict[str, Any], channel: str) -> None:
        do = item["do"]
        if do == "opt_out":
            self.store.cancel_timers(ctx.lead_id)
            await self.commerce.release_hold(ctx)
            await self._activity(ctx, "touchpoint", f"optout_{item.get('scope')}",
                                 f"Müşteri iletişimi reddetti (kapsam: {item.get('scope')}). Bekleyen takipler iptal edildi.")
        elif do == "release_hold":
            await self.commerce.release_hold(ctx)
        elif do == "handoff":
            reason = (ctx.handoff or {}).get("reason", "")
            await self._activity(ctx, "follow_up_task", "handoff",
                                 f"[İNSAN DEVRİ] {reason}\nMüşterinin isteği: {(ctx.handoff or {}).get('request', '')}\n"
                                 f"{ctx.capsule(self.kb.tier_name(ctx.tier_id))}")
        elif do == "callback":
            await self._activity(ctx, "follow_up_task", f"callback_{ctx.sim_count}",
                                 f"Geri arama isteği. Müşterinin sözü: {ctx.callback_note}")
        elif do == "followup_task":
            await self._activity(ctx, "follow_up_task", keys.digest(item["summary"]), item["summary"])
        elif do == "email_proposal":
            await self._email(ctx, "proposal")
        elif do == "email_receipt":
            await self._email(ctx, "receipt")

    async def _activity(self, ctx: LeadContext, kind: str, ref: Any, summary: str) -> None:
        key = keys.activity_key(self.run_key, ctx.lead_id, kind, ref)
        try:
            await self.effects.run(
                key, ctx.lead_id, f"activity_{kind}", {"summary": summary},
                lambda p: self.client.create_activity(ctx.lead_id, kind, p["summary"], key=key),
            )
        except (SandboxError, SandboxUnavailable) as err:
            self.store.trace("activity_failed", ctx.lead_id, {"kind": kind, "error": str(err)})

    async def _sync_crm(self, ctx: LeadContext) -> None:
        """Lead kaydını konuşmanın geldiği yere göre günceller. Yalnızca bizim temas ettiğimiz lead'ler."""
        if not ctx.transcript:
            return
        fields: dict[str, Any] = {}
        target = target_crm_stage(ctx)
        if stage_moves_forward(ctx.crm_stage, target):
            fields["deal_stage"] = target
        if ctx.budget_source == "customer" and ctx.budget_usd is not None:
            fields["budget_usd"] = ctx.budget_usd
        raised = [o for o in ctx.objections if o["status"] != "known"]
        if raised:
            fields["key_objection"] = normalize.objection_label(raised[-1]["type"])
        fields["preferred_language"] = normalize.language_tag(ctx.language, ctx.crm_language)
        fields["next_action"] = next_action_text(ctx)[:500]  # sözleşmedeki uzunluk sınırları
        fields["notes"] = ctx.capsule(self.kb.tier_name(ctx.tier_id))[:4000]
        for name in ctx.crm_rejected:
            fields.pop(name, None)
        for attempt in range(4):
            content = keys.digest(json.dumps(fields, sort_keys=True, ensure_ascii=False))
            if content == ctx.crm_digest:
                return
            key = keys.patch_key(self.run_key, ctx.lead_id, f"{content}_{attempt}")
            try:
                result = await self.effects.run(key, ctx.lead_id, "patch", fields,
                                                lambda p, key=key: self._patch(ctx, p, key))
            except SandboxError as err:
                if err.code == "PRECONDITION_FAILED":
                    resp = await self.client.lead(ctx.lead_id)
                    ctx.refresh_from_lead(resp.data, resp.etag)
                    if "deal_stage" in fields and not stage_moves_forward(ctx.crm_stage, fields["deal_stage"]):
                        fields.pop("deal_stage")
                    continue
                if err.code in ("VALIDATION_ERROR", "FIELD_NOT_WRITABLE"):
                    # Reddedilen alanlar çıkarılır, kalanı yeniden denenir: tek bir alan yüzünden tüm kayıt kaybolmaz.
                    rejected = _rejected_fields(err.details, fields) or (["deal_stage"] if "deal_stage" in fields else [])
                    self.store.trace("crm_field_rejected", ctx.lead_id, {"code": err.code, "fields": rejected})
                    for name in rejected:
                        fields.pop(name, None)
                        if name != "deal_stage" and name not in ctx.crm_rejected:  # aşama reddi geçici olabilir
                            ctx.crm_rejected.append(name)
                    if rejected and fields:
                        continue
                self.store.trace("crm_failed", ctx.lead_id, {"code": err.code})
                return
            except SandboxUnavailable:
                return
            ctx.crm_version = result.get("etag") or ctx.crm_version
            ctx.crm_stage = (result.get("data") or {}).get("deal_stage", ctx.crm_stage)
            ctx.crm_digest = content
            return

    async def _patch(self, ctx: LeadContext, fields: dict[str, Any], key: str) -> dict[str, Any]:
        resp = await self.client.patch_lead(ctx.lead_id, fields, key=key, if_match=ctx.crm_version)
        return {"data": resp.data, "etag": resp.etag}


def _rejected_fields(details: Any, fields: dict[str, Any]) -> list[str]:
    """Hata ayrıntısında adı geçen ve bizim gönderdiğimiz alanlar. ``details.issues`` alan yollarını listeler;
    biçimi kesin bilinmediği için metne çevrilip alan adı aranır."""
    return [name for name in fields if name in str(details or "")]
