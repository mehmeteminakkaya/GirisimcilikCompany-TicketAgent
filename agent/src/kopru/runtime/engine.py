"""Konuşma motoru: anla → kurallarla karar ver → hamle seç → yaz → doğrula (plan/EK-B).

Bu sürüm kural ve şablon tabanlıdır: çevrimdışı çalışır ve belirlenimcidir. LLM tabanlı
sürüm aynı arayüzü kullanacak; hamle maskesi, kanıt kartları ve doğrulayıcı değişmeden
kalacak, yalnızca "anla" ve "yaz" adımları modele devredilecek.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from ..config import Settings
from ..domain import moves as M
from ..domain.commerce import Commerce, Outcome
from ..domain.context import LeadContext
from ..domain.decision import fallback_tier, recommend_tier, written_channel
from ..guard import verify
from ..guard.verifier import _ACK_OPENERS, LIMITS, ack_ok
from ..kb import KnowledgeBase
from ..llm import templates as T
from ..llm.understanding import RuleUnderstander, Understanding
from ..llm.writer import accept as accept_rewrite
from ..textutil import fold, redact
from .store import Store

_TIME_HINT = re.compile(r"yarin|bugun|aksam|sabah|ogle|hafta|pazartesi|sali|carsamba|persembe|cuma|saat|\d|"
                        r"tomorrow|today|evening|morning|afternoon|week|monday|tuesday|wednesday|thursday|friday|o'clock")
_ASKING = {M.PROBE: "discovery", M.OFFER_HOLD: "offer_hold", M.ASK_CONFIRM: "order_confirm",
           M.NO_GUARANTEE: "check", M.OBJECTION: "check", M.NOT_IN_RECORDS: "pass_question"}
# Yanıtı kayıtlardan verilen konular (sıra, aynı turda birden fazla soru varsa önceliği belirler).
_ANSWER_TOPICS = ("includes", "payment", "contact", "invoice", "visa", "refund", "speakers", "venue", "dates", "eligibility", "availability",
                  "program", "networking", "audience", "who", "language")
# Müşteri aynı endişeyi yeniden dile getirdiğinde ilk paragraf yinelenmez ve hemen yer ayırma önerilmez
# (gerçek sandbox, 29 Kasım: aynı yanıtı ya da teklifi ikinci kez duyan persona o kanalı kapattı).
_REPEATABLE_CONCERNS = ("travel_cost", "online_value", "price")
_SPEAKERS_SAID = ("Konuşmacı isimleri", "Speaker names", "doğrulanmış bir konuşmacı", "no confirmed speaker")
_PROBLEM_KINDS = ("sold_out", "not_eligible", "confirm_missing")
_OPEN_TIER = "pass_community"  # girişimcilik ekosistemine ilgi duyan her profesyonele açık bilet
_NO_MORE_OFFERS = ("bir daha sormayin", "bir daha da sormayin", "tekrar sormayin", "sormayin artik", "teklif etmeyin",
                   "israr etmeyin", "ayirmayin", "ayirtmayin", "yer ayirma", "don't reserve", "do not reserve",
                   "don't ask me", "do not ask me", "stop asking", "don't ask again", "stop offering", "stop pushing")


_PASS_WORDS = ("ekibe ilet", "iletin", "iletir misiniz", "ilet lutfen", "pass it", "pass my question", "pass that",
               "pass this", "pass both", "pass them", "pass these", "pass those", "pass my questions",
               "forward it", "forward them", "forward my question")
_PICKUP_WORDS = ("buyrun", "efendim", "alo", "hello", "dinliyorum", "musait", "go ahead", "kisa tut", "vakt", "hizli",
                 "quick", "short", "time", "kim ", "kimsiniz", "who", "neden ar", "why", "ne icin", "konusabiliriz",
                 "tabii", "sure", "yes", "evet", "hayir", "no,")
_BRIEF_WORDS = ("kisa tut", "kisa kes", "kisaca", "hizli ol", "hizlica", "vaktim yok", "vaktim az", "keep it short",
                "keep it brief", "be brief", "make it quick", "be quick", "short on time")
_BYE_WORDS = ("iyi gunler", "gorusuruz", "gorusmek uzere", "hosca kal", "kolay gelsin", "iyi aksamlar", "bye",
              "take care", "have a good", "talk later", "kendinize iyi bakin")


def _has_any(text: str, needles: tuple[str, ...]) -> bool:
    return any(n in text for n in needles)
# Karşılama cümlesinin eklenebildiği turlar: müşterinin sorusuna, itirazına ya da beyanına verilen yanıtlar.
# Onay sorusu, sipariş sonucu, sorun bildirimi, kapanış ve devir gibi turlar şablondaki haliyle kalır.
_ACK_MOVES = frozenset({M.ANSWER, M.OBJECTION, M.NO_GUARANTEE, M.NOT_IN_RECORDS, M.RECOMMEND, M.PRICE, M.BUDGET,
                        M.MATCHMAKING, M.ELIGIBILITY, M.PROBE})


@dataclass
class Reply:
    text: str | None = None
    subject: str | None = None
    moves: list[str] = field(default_factory=list)
    end: bool = False
    disposition: str | None = None
    after: list[dict[str, Any]] = field(default_factory=list)
    violations: list[Any] = field(default_factory=list)
    fallback: bool = False
    core: str | None = None  # karşılama cümlesi olmadan şablon metni (tekrar denetimi bununla yapılır)


class Engine:
    def __init__(
        self,
        *,
        kb: Callable[[], KnowledgeBase],
        commerce: Commerce,
        store: Store,
        settings: Settings,
        understander: Any | None = None,
        writer: Any | None = None,
    ) -> None:
        self._kb, self.commerce, self.store, self.settings = kb, commerce, store, settings
        self.understander = understander or RuleUnderstander()
        self.writer = writer  # isteğe bağlı yazım katmanı (llm/writer.py); None ise şablon olduğu gibi gider
        self._tier_fit_note: str | None = None  # _apply_slots'un aynı turda açtırdığı ekip notu (await'siz okunur)
        self.greeted_now: set[str] = set()  # bu turda selamı ayrıca verilen müşteriler (agent._voice_call)
        self._acks: dict[tuple[str, str], str] = {}
        self._cores: dict[tuple[str, str], str] = {}  # kanaldaki son şablon metni (tekrar denetimi için)

    # ------------------------------------------------------------------ açılış ve hazır mesajlar

    def opening(self, ctx: LeadContext, channel: str, ask_time: bool = True) -> Reply:
        ctx.outreach_started = True
        if not ctx.tier_id:
            ctx.tier_id = recommend_tier(ctx.segment)
        if channel == "voice":
            parts = [(M.GREET, {"ask": ask_time})]
        elif not ctx.goal:
            parts = [(M.GREET, {}), (M.PROBE, {})]
        else:
            parts = [(M.GREET, {}), (M.ACK, {"kind": "share_offer"})]
        return self._finish(ctx, channel, parts, Reply())

    def identity(self, ctx: LeadContext) -> str:
        """Kısa kimlik cümlesi (yapay zekâ beyanı dahil)."""
        facts = T.Facts(self._kb(), ctx, "voice", ctx.language)
        return facts.t(f"Merhaba, {T._identity(facts)}.", f"Hello, {T._identity(facts)}.")

    def has_identity(self, ctx: LeadContext, text: str) -> bool:
        return T._identity(T.Facts(self._kb(), ctx, "voice", ctx.language)).lower() in text.lower()

    def recap(self, ctx: LeadContext, channel: str = "whatsapp") -> Reply:
        """Ses görüşmesinden sonraki yazılı özet."""
        facts = T.Facts(self._kb(), ctx, channel, ctx.language)
        ask = bool(ctx.quote) and not ctx.order and ctx.selling
        text = T.wa_recap(facts, ask_hold=ask)
        reply = self._verified(ctx, channel, text, ["recap"], facts, Reply())
        if reply.text and ask:
            ctx.set_pending(channel, {"type": "offer_hold"})
            ctx.hold_offered = ctx.price_presented = True
        for promise in ctx.promises:
            if channel in promise["what"]:
                promise["done"] = True
        return reply

    def email(self, ctx: LeadContext, kind: str) -> Reply:
        facts = T.Facts(self._kb(), ctx, "email", ctx.language)
        subject, body = T.email_receipt(facts) if kind == "receipt" else T.email_proposal(facts)
        reply = self._verified(ctx, "email", body, ["email"], facts, Reply(subject=subject))
        if reply.text and kind == "proposal":
            if ctx.quote:
                ctx.price_presented = True
            if ctx.selling and not ctx.pending("email"):
                ctx.set_pending("email", {"type": "offer_hold"})
            for promise in ctx.promises:
                if "e-posta" in promise["what"]:
                    promise["done"] = True
        return reply

    def notify(self, ctx: LeadContext, channel: str, parts: list[tuple[str, dict]]) -> Reply:
        """Olay kaynaklı bildirim (uygunluk sonucu, onaylanan sipariş)."""
        if not ctx.greeted.get(channel):  # bu kanaldaki ilk mesajsa kimlik ve yapay zekâ beyanıyla başlar
            parts = [(M.GREET, {})] + parts
        return self._finish(ctx, channel, parts, Reply(), force=True)

    def wrap_up(self, ctx: LeadContext, channel: str) -> Reply:
        """Tur bütçesi doldu: görüşmeyi yazılı takibe bağlayarak kapat."""
        target = None if ctx.no_followup else written_channel(ctx)  # yazılı takip istemeyene özet sözü verilmez
        reply = Reply()
        if target:
            ctx.preferred_channel = ctx.preferred_channel or target
            return self._finish(ctx, channel, [(M.CLOSE, {"kind": "followup", "to": ctx.preferred_channel})], reply,
                                end=True, disposition="follow_up_requested")
        return self._finish(ctx, channel, [(M.CLOSE, {"kind": "done"})], reply, end=True,
                            disposition="follow_up_requested")

    # ------------------------------------------------------------------ müşteri turu

    async def handle(self, ctx: LeadContext, channel: str, text: str) -> Reply:
        """Müşteri turunu işler. Ajan bir önceki sözünün aynısını söylemek üzereyse döngü kırılır:
        seste görüşme yazılı takibe bağlanarak kapatılır, yazılı kanalda aynı mesaj yeniden gönderilmez."""
        previous = next((t["text"] for t in reversed(ctx.transcript)
                         if t["channel"] == channel and t["speaker"] == "agent"), None)
        last_core = self._cores.get((ctx.lead_id, channel))
        reply = await self._handle(ctx, channel, text)
        # Tekrar, gönderilen metinle değil şablon metniyle ölçülür: karşılama cümlesi ya da yazım katmanı metni
        # değiştirse de aynı yanıtı yinelemek üzere olduğumuz anlaşılır.
        same = reply.text == previous or bool(reply.core and previous and previous.endswith(reply.core)) \
            or bool(reply.core and reply.core == last_core)
        if reply.text and same and not reply.end:
            ctx.transcript.pop()  # tekrarlanan söz kayda geçmez
            ctx.touches[channel] = max(0, ctx.touches.get(channel, 1) - 1)
            ctx.set_pending(channel, None)
            self.store.trace("repeat_avoided", ctx.lead_id, {"channel": channel, "text": reply.text})
            # Müşteri bir şey soruyorsa konuşma kesilmez ve susulmaz: elimizde daha net bir yanıt olmadığı
            # dürüstçe söylenir ve soruyu ekibe iletmek önerilir. Bu da az önce söylendiyse eski davranış geçerli.
            told = bool(previous) and ("ötesinde kayıtlarımda" in previous or "beyond what I just told you" in previous)
            asked = [c for c in re.split(r"[,.;!]", text) if "?" in c]
            if asked and all(_has_any(fold(c), _BRIEF_WORDS) for c in asked) and ctx.quote and not ctx.order                     and not ctx.no_more_offers and "kısa tutuyorum" not in (previous or "") and "keep it short" not in (previous or ""):
                # "Kısa tutabilir miyiz?": yanıtlanamayan bir soru değil. Tek cümleyle sıradaki adıma dönülür.
                short = self._finish(ctx, channel, [(M.ACK, {"kind": "brief"}), (M.OFFER_HOLD, {})],
                                     Reply(after=list(reply.after)))
                if short.text:
                    return short
            if "?" in text and not told:
                honest = self._finish(ctx, channel, [(M.NOT_IN_RECORDS, {"beyond": True})], Reply(after=list(reply.after)),
                                      force=True)
                if honest.text:
                    return honest
            if channel == "voice" and not text.strip():
                closing = self.wrap_up(ctx, channel)  # müşteri sustu: görüşme yazılı takibe bağlanarak kapanır
                closing.after = reply.after + closing.after
                return closing
            if channel == "voice" and "?" not in text and _has_any(fold(text), _BYE_WORDS):
                # Müşteri vedalaşıyor: bu bir tıkanma değildir; kısa ve nazik kapanış yapılır.
                closing = self._finish(ctx, channel, [(M.CLOSE, {"kind": "done"})], Reply(), end=True,
                                       disposition="completed" if ctx.order else "follow_up_requested", force=True)
                closing.after = reply.after + closing.after
                return closing
            standby = T.ack(T.Facts(self._kb(), ctx, channel, ctx.language), {"kind": "standby"})
            if channel == "voice" and "?" not in text and previous != standby:
                # Anlaşılamayan kısa bir söz ("hmm", "bilmem", "make it 1") görüşmeyi kapatma sebebi değildir:
                # bir kez kısa bir cümleyle karşılanır. Yinelenirse aşağıdaki kapanış geçerlidir.
                waiting = self._finish(ctx, channel, [(M.ACK, {"kind": "standby"})], Reply(after=list(reply.after)), force=True)
                if waiting.text:
                    return waiting
            if channel == "voice":
                # Aynı şeyi üçüncü kez söylemek yerine görüşme dürüstçe ekibe bağlanır.
                target = written_channel(ctx)
                closing = self._finish(ctx, channel, [(M.CLOSE, {"kind": "stuck", "to": target})], Reply(), end=True,
                                       disposition="follow_up_requested", force=True)
                if not closing.text:
                    closing = self.wrap_up(ctx, channel)
                closing.after = reply.after + closing.after + [{"do": "followup_task", "summary": (
                    "Müşteri aynı soruyu yineledi ve ajan yeni bir yanıt veremedi; ekipten dönüş gerekli. "
                    f"Müşterinin son sözü: {redact(text)[:300]}")}]
                return closing
            reply.text = None
        return reply

    async def _handle(self, ctx: LeadContext, channel: str, text: str) -> Reply:
        voice = channel == "voice"
        pending = ctx.pending(channel)
        if pending is not None and not isinstance(pending, dict):
            # Canlı koşu (29 Kasım): kayıtta bekleyen soru düz metin olarak kalmış; anlayıcı çöküyordu.
            pending = {"type": str(pending)}
        text = redact(text)  # kart, telefon ve adres bilgisi anlayıcıya, döküme ve CRM'e hiç ulaşmaz
        understand = self.understander.understand
        if getattr(self.understander, "blocking", False):
            # Model çağrısı ağ beklerken diğer lead'lerin işi durmasın diye ayrı iş parçacığında yapılır.
            u: Understanding = await asyncio.to_thread(understand, text, channel=channel, pending=pending,
                                                       default_lang=ctx.language)
        else:
            u = understand(text, channel=channel, pending=pending, default_lang=ctx.language)
        ctx.add_turn(channel, "customer", text)
        if u.injection:
            # Talimat enjeksiyonu içeren mesajdan bilgi alınmaz: içindeki "fiyat 10 dolar", "siparişi onayla" gibi
            # ifadeler bütçe, bilet, adet ya da onay sayılmaz.
            u.slots.clear()
            u.purchase, u.other_question = "none", False
        self._acks.pop((ctx.lead_id, channel), None)
        if u.ack and not (u.opt_out or u.injection or u.handoff or u.not_interested):
            self._acks[(ctx.lead_id, channel)] = u.ack
        ctx.touches[channel] = 0
        self.store.trace("understand", ctx.lead_id, {"channel": channel, "text": text, "pending": pending, "u": asdict(u)})
        reply = Reply()
        ctx.language = u.wants_language or u.language or ctx.language
        if not ctx.tier_id:
            ctx.tier_id = recommend_tier(ctx.segment)

        # 1. Opt-out: her şeyden önce gelir.
        if u.opt_out:
            ctx.suppress(u.opt_out, "customer_opt_out")
            if u.opt_out == "all":
                ctx.not_interested = True
            reply.after.append({"do": "opt_out", "scope": u.opt_out})
            if u.opt_out in ("all", channel):
                if voice:  # canlı oturumda tek cümlelik kapanış; yazılı kanalda hiçbir şey gönderilmez
                    return self._finish(ctx, channel, [(M.CLOSE, {"kind": "opt_out", "scope": u.opt_out})], reply, end=True,
                                        disposition="not_interested", force=True)
                return reply

        # 2. İnsana devir.
        if u.handoff:
            ctx.handoff = {"reason": "müşteri bir yetkiliyle görüşmek istedi", "request": text[:300]}
            ctx.clear_pending()
            reply.after.append({"do": "handoff"})
            return self._finish(ctx, channel, [(M.HANDOFF, {})], reply, end=voice, disposition="follow_up_requested")

        # 3. İlgisizlik. Paylaşım teklifine ya da "bu tarihlerde katılabilir misiniz" sorusuna hayır da böyledir.
        declined_offer = bool(pending) and pending["type"] == "schedule_check" and u.negate \
            and not u.affirm and not u.questions
        # "Bileti ve fiyatı paylaşayım mı?" sorusuna hayır bir ilgisizlik beyanı değildir: müşteri yalnızca soru
        # sormak istiyor olabilir. Görüşme kapatılmaz; teklif de yinelenmez.
        if bool(pending) and pending["type"] == "share_offer" and u.negate and not u.affirm and not u.questions \
                and not u.not_interested and u.purchase == "none":
            ctx.no_more_offers = True
            ctx.set_pending(channel, None)
            return self._finish(ctx, channel, [(M.ACK, {"kind": "standby"})], reply)
        # Tarih sorusuna yeniden "katılamam" yanıtı: aynı soru ikinci kez sorulmaz.
        cannot_attend = bool(pending) and pending["type"] == "schedule_check" and "schedule" in u.objections
        if (u.not_interested or declined_offer or cannot_attend) and u.purchase not in ("explicit_yes", "intent"):
            ctx.not_interested = True
            ctx.clear_pending()
            reply.after.append({"do": "release_hold"})
            return self._finish(ctx, channel, [(M.CLOSE, {"kind": "not_interested"})], reply, end=voice,
                                disposition="not_interested")

        # 4. Erteleme ve geri arama.
        waiting_time = bool(pending) and pending["type"] == "callback_time"
        if waiting_time or (u.busy and u.purchase == "none" and not u.questions):
            ctx.callback_note = (u.callback_note or text).strip()[:200]
            if waiting_time or _TIME_HINT.search(fold(text)):
                reply.after.append({"do": "callback"})
                ctx.clear_pending()
                return self._finish(ctx, channel, [(M.CALLBACK, {"phase": "noted"})], reply, end=voice,
                                    disposition="callback_requested")
            return self._finish(ctx, channel, [(M.CALLBACK, {"phase": "ask"})], reply)

        # 4b. Yazılı takip istemiyor ("özet göndermeyin, ben dönerim"): opt-out değildir ama uyulur. Görüşme
        # nazikçe kapanır; sonrasında özet ya da bilgilendirme gönderilmez.
        if u.declines_followup and u.purchase == "none" and not u.questions and not ctx.order:
            ctx.no_followup = True
            ctx.clear_pending()
            return self._finish(ctx, channel, [(M.CLOSE, {"kind": "later"})], reply, end=voice,
                                disposition="follow_up_requested", force=True)

        # 5. Yalnızca teşekkür veya veda.
        farewell = "?" not in text and _has_any(fold(text), _BYE_WORDS)
        # Müşteri vedalaşırken "sorumu da iletin" dediyse görev açılır ve teyit edilir; ardına teklif eklenmez.
        passing = bool(ctx.open_question) and _has_any(fold(text), _PASS_WORDS) and not u.negate
        if passing and "combine" in u.questions and not u.codes:
            u.questions.remove("combine")  # "ikisini de iletin" bir kod birleştirme sorusu değildir
        substantive = bool(u.questions or u.objections or u.purchase != "none" or u.wants_channel or u.slots
                           or u.wants_language)
        if (u.thanks or farewell) and not substantive:
            closing: list[tuple[str, dict]] = []
            if passing:
                reply.after.append({"do": "followup_task", "summary": (
                    f"Müşterinin kayıtlardan yanıtlanamayan sorusu ekibe iletildi: {ctx.open_question[:600]}")})
                ctx.open_question = None
                closing.append((M.ACK, {"kind": "passed"}))
            if voice:
                return self._finish(ctx, channel, closing + [(M.CLOSE, {"kind": "done"})], reply, end=True,
                                    disposition="completed" if ctx.order else "follow_up_requested", force=True)
            return self._finish(ctx, channel, closing, reply, force=True) if closing else reply
        ctx.engaged = True

        parts: list[tuple[str, dict]] = []
        if u.wants_language:
            parts.append((M.ACK, {"kind": "language"}))
        self._tier_fit_note = None
        self._apply_slots(ctx, u, parts, pending, text)
        if self._tier_fit_note:
            reply.after.append({"do": "followup_task", "summary": self._tier_fit_note})
        if ctx.quantity > 10:
            ctx.handoff = {"reason": "10'dan fazla bilet talebi", "request": text[:300]}
            reply.after.append({"do": "handoff"})
            return self._finish(ctx, channel, [(M.HANDOFF, {})], reply, end=voice, disposition="follow_up_requested")

        # Yanıtlayamadığımız soruyu ekibe iletme teklifine açık evet: takip görevi açılır.
        # Müşteri açıkça "iletin" derse de açılır: o turda başka bir şey sorulmuş, satın almaya geçilmiş ya da
        # bekleyen soru başka bir soruyla değişmiş olsa bile iletme isteği kaybolmaz.
        said_yes = bool(pending) and pending["type"] == "pass_question" and u.affirm and not u.negate \
            and not u.hedge and not u.questions
        asked_to_pass = bool(ctx.open_question) and _has_any(fold(text), _PASS_WORDS) and not u.negate
        if asked_to_pass and "combine" in u.questions and not u.codes:
            u.questions.remove("combine")  # "ikisini de iletin" bir kod birleştirme sorusu değildir
        if said_yes or asked_to_pass:
            question = str(ctx.open_question or (pending or {}).get("question") or "")[:600]
            reply.after.append({"do": "followup_task",
                                "summary": f"Müşterinin kayıtlardan yanıtlanamayan sorusu ekibe iletildi: {question}"})
            parts.append((M.ACK, {"kind": "passed"}))
            ctx.open_question = None

        # Eşleştirme başvurusu teklifine açık evet: başvuru açılır; durum "talep edildi" olarak aktarılır.
        if pending and pending["type"] == "matchmaking_offer" and u.affirm and not u.negate and not u.hedge and not u.questions:
            note = f"Müşteri eşleştirme başvurusu istedi. Hedef: {ctx.goal or '-'}"
            made = await self.commerce.request_matchmaking(ctx, pending["slot_id"], note=note)
            parts.append((M.MATCHMAKING, {"phase": "requested"}) if made.ok else (M.PROBLEM, {"kind": "system"}))

        # 6. Satın alma sinyalleri.
        confirming = bool(pending) and pending["type"] == "order_confirm"
        # Yer ayırma teklifine hayır ya da "bir daha sormayın": müşteri kendisi istemedikçe teklif yinelenmez.
        refused = _has_any(fold(text), _NO_MORE_OFFERS)
        if u.purchase == "explicit_no" or refused:
            ctx.no_more_offers = True
        elif u.purchase in ("intent", "explicit_yes"):
            ctx.no_more_offers = False
        if refused and not confirming and not u.questions and u.purchase in ("none", "explicit_no"):
            # "Yer ayırmayın, bir daha da sormayın": tek cümleyle kabul edilir; başka bir şey eklenmez.
            ctx.set_pending(channel, None)
            return self._finish(ctx, channel, parts + [(M.ACK, {"kind": "no_hold"})], reply)
        if confirming and u.purchase == "explicit_yes":
            return await self._after_confirm(ctx, channel, await self.commerce.confirm(ctx), reply, parts)
        if confirming and u.purchase == "explicit_no":
            reply.after.append({"do": "release_hold"})
            ctx.set_pending(channel, None)
            # Ret açık: yer serbest bırakılır ve "neden?" diye üstelenmez.
            return self._finish(ctx, channel, parts + [(M.CLOSE, {"kind": "declined"})], reply)
        if not confirming and u.purchase == "intent" and ctx.selling:
            return await self._to_confirmation(ctx, channel, reply, parts)
        if not confirming and u.purchase == "explicit_no":
            # Yer ayırma teklifine hayır: ısrar edilmez ve soru sorulmaz; kapı açık bırakılır.
            return self._finish(ctx, channel, parts + [(M.ACK, {"kind": "no_hold"})], reply)

        # 7. Sorular ve itirazlar.
        greeting_answer = bool(pending) and pending["type"] == "bad_time"
        # Açılış sorusuna verilen "Efendim, buyrun?" ya da "kısa tutabilir miyiz?" bir bilgi sorusu değildir.
        # Ama müşteri selamın ardından gerçek bir soru sorduysa ("otopark var mı?") o soru yok sayılmaz.
        # Selam sözcüğü içeren bir cümlenin ardından ayrı bir soru geldiyse ("Evet müsaitim, otopark var mı?")
        # o soru gerçektir: yalnızca soru taşıyan TÜM parçalar selam kalıbıysa yok sayılır.
        asked = [c for c in re.split(r"[,.;!]", text) if "?" in c]
        pickup = all(_has_any(fold(c), _PICKUP_WORDS) or len(c.split()) < 2 for c in asked)
        # "Kısa tutabilir miyiz?" bilgi sorusu değil, bir ricadır: "kayıtlarımda yok" denmez, sıradaki adım kısa söylenir.
        brief = bool(asked) and all(_has_any(fold(c), _BRIEF_WORDS) for c in asked)
        reactive = await self._reactive(ctx, channel, u, text, reply,
                                        allow_unknown=not ((greeting_answer and pickup) or brief))

        # 8. Kanal değiştirme isteği.
        if u.wants_channel:
            target = u.wants_channel if ctx.channel_open(u.wants_channel) else None
            if voice:
                target = target if target in ("whatsapp", "email") else written_channel(ctx)
                if target:
                    ctx.preferred_channel = target
                    ctx.promises.append({"what": f"özet ({target})", "done": False})
                    closing = self._statements(reactive) + [(M.CHANNEL_SWITCH, {"to": target, "closing": True})]
                    return self._finish(ctx, channel, parts + closing, reply, end=True, disposition="follow_up_requested")
            elif target == "email" and channel != "email":
                # Bileti almış müşteriye satış teklifi değil, sipariş özeti gider. Özet zaten gittiyse ya da
                # iptal/devir konuşuluyorsa hiçbir şey gönderilmez ve "gönderiyorum" denmez.
                emailed = any(t["channel"] == "email" and t["speaker"] == "agent" for t in ctx.transcript)
                if ctx.order and (emailed or ctx.cancel_requested or "cancel" in u.questions):
                    pass
                elif ctx.order:
                    reply.after.append({"do": "email_receipt"})
                    parts.append((M.CHANNEL_SWITCH, {"to": "email", "what": "receipt"}))
                else:
                    reply.after.append({"do": "email_proposal"})
                    ctx.promises.append({"what": "program özeti (e-posta)", "done": False})
                    parts.append((M.CHANNEL_SWITCH, {"to": "email", "what": "program"}))

        # 9. İleriye dönük tek adım.
        parts += reactive
        if any(move == M.ANSWER and p.get("topic") == "includes" for move, p in reactive):
            ctx.recommended = True  # biletin ne verdiği az önce sayıldı; öneri cümlesi aynı listeyi yinelemesin
        asking = any(move in (M.NO_GUARANTEE, M.OBJECTION, M.NOT_IN_RECORDS) and p.get("ask", True)
                     for move, p in reactive) or any(
            (move == M.BUDGET and p.get("over")) or (move == M.MATCHMAKING and p.get("slot_id")) for move, p in reactive)
        if not asking:
            hesitant = "think" in u.objections or u.purchase == "interest"
            if confirming and not hesitant and (ctx.hold or {}).get("state") == "active":
                parts.append((M.ASK_CONFIRM, {}))  # soruyu yanıtladık; onay sorusu yeniden sorulur
            elif confirming and hesitant:
                ctx.set_pending(channel, None)
                parts.append((M.OBJECTION, {"type": "think"}))
            else:
                steps = await self._next_step(ctx)
                if (reactive and steps == [(M.PROBE, {})] and "tier_id" in u.slots
                        and all(m == M.ANSWER and p.get("topic") == "eligibility" for m, p in reactive)):
                    # Müşteri bileti adıyla anıp uygunluğunu sordu ("Investor Pass alabilir miyim?"): keşif ya da
                    # "paylaşayım mı" sorusu atlanır; öneri (uygunluk kuralıyla birlikte), fiyat ve teklif söylenir.
                    ctx.probed = True
                    steps = await self._next_step(ctx)
                if any(move == M.RECOMMEND for move, _ in steps):
                    parts = [p for p in parts if not (p[0] == M.ANSWER and p[1].get("topic") == "eligibility")]
                if reactive and steps == [(M.PROBE, {})]:
                    # Az önce bir soruyu yanıtladık: ardına ilgisiz bir keşif sorusu yapıştırmak yerine ilerlemeyi
                    # müşteriye bırakan tek soru sorulur. Fiyat bu turda zaten söylendiyse "fiyatı paylaşayım mı"
                    # diye sorulmaz; sıradaki adım yer ayırma teklifidir.
                    priced = any(self._states_price(p) or (p[0] == M.ANSWER and p[1].get("topic") == "price") for p in parts)
                    steps = [] if ctx.no_more_offers else \
                        [(M.OFFER_HOLD, {})] if priced and ctx.quote else [(M.ACK, {"kind": "share_offer"})]
                    ctx.probed = True
                # Fiyat tek kez söylenir: öneriyle birlikte geliyorsa ayrı fiyat yanıtı çıkarılır,
                # fiyat zaten bir yanıtın içindeyse ayrıca tekrarlanmaz.
                if any(move == M.PRICE for move, _ in steps):
                    parts = [p for p in parts if not (p[0] == M.ANSWER and p[1].get("topic") == "price")]
                if any(self._states_price(p) for p in parts):
                    steps = [s for s in steps if s[0] != M.PRICE]
                parts += steps
        if not parts:
            if not ctx.selling:
                # Satış bitti (sipariş, ret ya da devir) ve müşteri bir şey sormuyor: konuşma uzatılmaz.
                if voice:
                    return self._finish(ctx, channel, [(M.CLOSE, {"kind": "done"})], reply, end=True,
                                        disposition="completed" if ctx.order else "follow_up_requested")
                return reply
            parts = [(M.CLARIFY, {})]
        return self._finish(ctx, channel, parts, reply)

    # ------------------------------------------------------------------ yardımcı adımlar

    def _apply_slots(self, ctx: LeadContext, u: Understanding, parts: list, pending: dict | None, text: str) -> None:
        # Daha uygun fiyatlı bilet teklifine yanıt: evet ise o bilete geçilir, hayır ise mevcut bilet kalır.
        if pending and pending["type"] == "tier_choice" and "tier_id" not in u.slots:
            if u.affirm and not u.negate and not u.hedge and pending.get("fallback"):
                u.slots["tier_id"] = pending["fallback"]
        # Sunucunun uygunluk nedeniyle reddettiği bilet yeniden istenirse bilet ve rol değiştirilmez;
        # durum kısa haliyle yinelenir.
        asked_tier = u.slots.get("tier_id") or (recommend_tier(u.slots["segment"]) if u.slots.get("segment") else None)
        if asked_tier in ctx.blocked_tiers:
            u.slots.pop("tier_id", None)
            u.slots.pop("segment", None)
            u.purchase = "none"  # "hemen kesin" isteği reddedilen bilet içindir; başka bilete yer ayırma sayılmaz
            parts.append((M.PROBLEM, {"kind": "not_eligible", "tier": asked_tier}))
        # Müşteri kendi rolünü söyledi ve başka bir profile tanımlı bir bileti adıyla istiyor (örneğin "kurucu
        # değilim, şirkette çalışıyorum" diyen biri Founder Pass istiyor). Onay gerektiren biletlerde uygunluğa
        # organizatör karar verir; onay gerektirmeyen bilette böyle bir denetim yoktur, bu yüzden ajan bileti
        # değiştirmez: durumu söyler, beyan edilen role uyan bileti önerir ve talebi bir kez ekibe not eder.
        tier_fit: tuple[str, dict] | None = None
        declared = u.slots.get("segment") or (ctx.segment if ctx.segment_source == "customer" else None)
        named, fit = u.slots.get("tier_id"), recommend_tier(declared) if declared else None
        startup_team = _has_any(fold(text), ("startup", "start-up", "girisim", "scale-up", "kurucu ortag", "co-founder",
                                             "cofounder"))
        # Müşterinin sorusunda bir bilet adının geçmesi ("Founder Pass ile yatırımcı görüşmesi garanti mi?") o bileti
        # istediği anlamına gelmez (gerçek sandbox, 29 Kasım: operatör ve öğrenci müşterilere bu yüzden Founder Pass
        # satıldı). Bilet role göre belirlenir: kayıttaki ya da beyan edilen role uymayan bir bilet adı yalnızca
        # anıldıysa yok sayılır; müşteri onu açıkça istiyorsa aşağıdaki açıklama yapılır.
        known = u.slots.get("segment") or ctx.segment
        role_tier = recommend_tier(known) if known else None
        wants_named = u.purchase in ("intent", "explicit_yes") or bool({"eligibility", "recommend"} & set(u.questions))
        if (named and role_tier and named != role_tier and named != _OPEN_TIER and not startup_team and not wants_named
                and not declared):
            u.slots.pop("tier_id")
            named = None
        if (named and not fit and role_tier and named != role_tier and named != _OPEN_TIER and self._kb().tier(named)
                and not self._kb().requires_approval(named) and not startup_team):
            fit, declared = role_tier, known  # kayıttaki role uymayan, onay gerektirmeyen bileti açıkça istiyor
        if (named and fit and named != fit and named != _OPEN_TIER and self._kb().tier(named)
                and not self._kb().requires_approval(named) and not startup_team):
            u.slots.pop("tier_id")
            u.purchase = "none"
            if ctx.tier_id != fit and "segment" not in u.slots:
                ctx.tier_id = fit
                ctx.recommended = ctx.price_presented = ctx.hold_offered = False
            told = any(t["speaker"] == "agent" and ("farklı bir profil için tanımlı" in t["text"]
                                                    or "defined for a different profile" in t["text"])
                       for t in ctx.transcript)
            tier_fit = (M.ANSWER, {"topic": "tier_fit", "tier": named})
            u.questions = [q for q in u.questions if q != "eligibility"]
            if "recommend" not in u.questions:
                u.questions.append("recommend")
            if not told:
                self._tier_fit_note = (
                    f"Müşteri {self._kb().tier_name(named)} istedi; kendi beyan ettiği rol: {declared}. Ajan bileti "
                    f"değiştirmedi ve {self._kb().tier_name(fit)} önerdi. Ekipten değerlendirme gerekli.")
        tier_id = u.slots.get("tier_id")
        if tier_id and tier_id != ctx.tier_id and self._kb().tier(tier_id):
            ctx.tier_id = tier_id
            ctx.recommended = ctx.price_presented = ctx.hold_offered = False
            ctx.budget_noted = True
        segment = u.slots.get("segment")
        if segment and segment != ctx.segment:
            ctx.segment, ctx.segment_source = segment, "customer"
            ctx.tier_id = recommend_tier(segment)
            ctx.recommended = ctx.price_presented = ctx.hold_offered = False
            parts.append((M.ACK, {"kind": "segment"}))
        elif segment:
            ctx.segment_source = "customer"  # kayıttaki rolü müşteri kendi sözüyle doğruladı
        if tier_fit:
            parts.append(tier_fit)
        if "budget_usd" in u.slots:
            ctx.budget_usd, ctx.budget_source = float(u.slots["budget_usd"]), "customer"
        quantity = u.slots.get("quantity")
        if quantity and quantity != ctx.quantity:
            ctx.quantity = int(quantity)
            ctx.price_presented = False
            parts.append((M.ACK, {"kind": "quantity"}))
        answering = pending and pending["type"] == "discovery"
        # Keşif sorusuna verilen yanıt hedef olarak kaydedilir; soru, itiraz ya da rol beyanı hedef değildir.
        plain = (not u.questions and not u.objections and "segment" not in u.slots and u.purchase == "none"
                 and "?" not in text and not u.wants_channel and not u.thanks and not u.busy)
        if answering and not ctx.goal and plain and len(text.strip()) > 2:
            ctx.goal, ctx.goal_source = text.strip()[:200], "customer"

    async def _to_confirmation(self, ctx: LeadContext, channel: str, reply: Reply, parts: list) -> Reply:
        """Müşteri almak istediğini söyledi: yer ayır ve onay sorusunu sor."""
        kb = self._kb()
        if kb.requires_approval(ctx.tier_id) and not ctx.eligibility:
            note = f"Müşteri {kb.tier_name(ctx.tier_id)} almak istediğini belirtti (segment: {ctx.segment})."
            await self.commerce.request_eligibility(ctx, note=note)
        held = await self.commerce.ensure_hold(ctx)
        if held.ok and held.kind == "order":
            return self._finish(ctx, channel, parts + [(M.ORDER_RESULT, {})], reply)
        if held.ok and ctx.price_presented:
            # Müşteri fiyatı duyduktan sonra "alıyorum" dedi. Gerçek sandbox böyle bir mesajda müşteri onayını
            # kendisi kaydediyor (customer.approval_recorded). Onayın hakemi sunucudur: confirm denenir;
            # sunucuda onay kaydı yoksa (422) sipariş oluşmaz ve onay sorusu sorulur.
            out = await self.commerce.confirm(ctx)
            if out.ok or out.kind not in ("confirm_missing", "reconfirm"):
                return await self._after_confirm(ctx, channel, out, reply, parts)
            held = await self.commerce.ensure_hold(ctx)
        if held.ok:
            return self._finish(ctx, channel, parts + [(M.ASK_CONFIRM, {})], reply)
        return self._problem(ctx, channel, held, reply, parts)

    async def _after_confirm(self, ctx: LeadContext, channel: str, out: Outcome, reply: Reply, parts: list) -> Reply:
        voice = channel == "voice"
        if out.ok and out.kind == "order":
            # Sipariş özeti e-postası yalnızca kesinleşen sipariş için gider; onay bekleyen
            # siparişte aynı bildirim iki kanaldan tekrarlanmaz, sonuç gelince gönderilir.
            # Onay e-postada verildiyse sonuç aynı yazışmada bildirilir; ayrıca özet e-postası gönderilmez.
            email_open = (ctx.channel_open("email") and (ctx.order or {}).get("state") == "confirmed_mock"
                          and channel != "email")
            if email_open:
                reply.after.append({"do": "email_receipt"})
            # Sesli görüşmeden sonra özet WhatsApp'tan da gider (müşteri e-postayı seçmediyse); söylenen bununla uyuşmalı.
            whatsapp_recap = voice and ctx.preferred_channel != "email" and ctx.channel_open("whatsapp")
            parts.append((M.ORDER_RESULT, {"email": email_open, "whatsapp": whatsapp_recap, "closing": voice}))
            return self._finish(ctx, channel, parts, reply, end=voice, disposition="completed")
        if out.kind in ("confirm_missing", "reconfirm"):
            if out.kind == "confirm_missing":
                ctx.confirm_attempts += 1
                parts.append((M.PROBLEM, {"kind": "confirm_missing"}))
                if ctx.confirm_attempts >= 2:
                    ctx.set_pending(channel, None)
                    reply.after.append({"do": "followup_task", "summary": "Müşteri onayı sistemde görülmedi; sipariş oluşturulmadı."})
                    return self._finish(ctx, channel, parts, reply)
            held = await self.commerce.ensure_hold(ctx)
            if held.ok:
                return self._finish(ctx, channel, parts + [(M.ASK_CONFIRM, {})], reply)
            out = held
        return self._problem(ctx, channel, out, reply, parts)

    def _problem(self, ctx: LeadContext, channel: str, out: Outcome, reply: Reply, parts: list) -> Reply:
        if out.kind == "suppressed":
            return reply
        ctx.set_pending(channel, None)
        kind = out.kind if out.kind in _PROBLEM_KINDS else "system"
        if kind in ("system", "sold_out"):
            reply.after.append({"do": "followup_task", "summary": f"Sipariş tamamlanamadı ({kind}); müşteriye dönüş gerekli."})
        return self._finish(ctx, channel, parts + [(M.PROBLEM, {"kind": kind})], reply)

    async def _reactive(
        self, ctx: LeadContext, channel: str, u: Understanding, text: str, reply: Reply, *, allow_unknown: bool = True
    ) -> list[tuple[str, dict]]:
        topics, objections = set(u.questions), set(u.objections)
        if u.wants_channel:
            topics.discard("program")
        if u.wants_language:
            topics.discard("language")  # dile geçme isteği "elbette, ... devam edelim" ile zaten yanıtlanır
        # Daha önce yanıtlanmış bir endişe yeniden geliyorsa (dili ya da kanalı değişmiş olsa da) kısa yanıt verilir.
        again = {o["type"] for o in ctx.objections if o["status"] == "addressed" and o["type"] in _REPEATABLE_CONCERNS}
        # Fiyat itirazı: bütçe yeni söylendiyse ve bütçe karşılaştırması (daha uygun bilet) henüz yapılmadıysa
        # bu bir tekrar değildir; o karşılaştırma bir kez yapılır.
        over_budget = bool(ctx.quote) and ctx.budget_usd is not None \
            and float(ctx.quote["final_price_usd"]) > float(ctx.budget_usd)
        if "price" in again and (not ctx.price_presented or (over_budget and not ctx.budget_noted)):
            again.discard("price")
        if "speakers" in topics and any(t["speaker"] == "agent" and any(k in t["text"] for k in _SPEAKERS_SAID)
                                        for t in ctx.transcript):
            topics.discard("speakers")
            objections.add("speakers_again")
        out: list[tuple[str, dict]] = []
        if "cancel" in topics:
            topics.discard("cancel")
            if ctx.order:
                # Sipariş sonrası iptal isteği: durum açıkça söylenir, talep bir kez ekibe iletilir. İade kuralı
                # ve başka kalıp yanıtlar bu turda araya girmez.
                if not ctx.cancel_requested:
                    ctx.cancel_requested = True
                    reply.after.append({"do": "followup_task", "summary": (
                        f"[İPTAL TALEBİ] Müşteri siparişinin iptalini istedi ({ctx.order.get('order_id')}). Ajan iptal "
                        f"etmedi; ekipten yazılı dönüş bekleniyor. Müşterinin sözü: {text[:300]}")})
                return [(M.ANSWER, {"topic": "cancel"})]
        if topics & {"price", "discount", "combine"} or "price" in objections:
            quoted = await self.commerce.ensure_quote(ctx)
            if not quoted.ok:
                return [(M.PROBLEM, {"kind": quoted.kind if quoted.kind in _PROBLEM_KINDS else "system"})]
        if "schedule" in objections:  # katılamayacak müşteriye başka bir şey anlatılmaz
            ctx.raise_objection("schedule", text)
            return [(M.OBJECTION, {"type": "schedule"})]
        if "investor_guarantee" in objections or "guarantee" in topics:
            again = any(o["type"] == "investor_guarantee" and o["status"] == "addressed" for o in ctx.objections)
            ctx.raise_objection("investor_guarantee", text)
            if not ctx.goal:
                # Yatırımcı görüşmesini soran müşterinin hedefi bellidir; ayrıca "önceliğiniz hangisi" diye sorulmaz.
                ctx.goal = "yatırımcılarla görüşmek" if ctx.language != "en" else "meeting investors"
                ctx.goal_source = "inferred"  # müşterinin sözü değil, sorusundan çıkarım; CRM notunda böyle görünür
            if again:
                # Müşteri üsteliyor ("o zaman ne işe yarıyor?"): aynı paragraf yinelenmez. Kısa yanıt bir kez verilir,
                # hemen ardından biletin gerçekten ne verdiği kayıttan söylenir; sonraki üstelemelerde yalnızca içerik.
                short = T.no_guarantee(T.Facts(self._kb(), ctx, channel, ctx.language), {"again": True})
                if not any(t["speaker"] == "agent" and short in t["text"] for t in ctx.transcript):
                    out.append((M.NO_GUARANTEE, {"again": True, "ask": False}))
                out.append((M.ANSWER, {"topic": "includes"}))
                topics.discard("includes")
            else:
                out.append((M.NO_GUARANTEE, {}))
        if "speakers_again" in objections:
            out.append((M.OBJECTION, {"type": "speakers", "again": True}))
        if "travel_cost" in objections:
            ctx.raise_objection("travel_cost", text)
            out.append((M.OBJECTION, {"type": "travel_cost", "again": "travel_cost" in again}))
        elif "travel" in topics:
            out.append((M.ANSWER, {"topic": "travel"}))
        if "combine" in topics:
            out.append((M.ANSWER, {"topic": "combine"}))
        elif "price" in objections and "price" in again and not u.codes:
            ctx.raise_objection("price", text)
            out.append((M.OBJECTION, {"type": "price", "again": True}))
        elif "price" in objections:
            ctx.raise_objection("price", text)
            out.append((M.OBJECTION, {"type": "price", "ask": ctx.budget_usd is None, "codes": u.codes}))
        elif "discount" in topics:
            out.append((M.ANSWER, {"topic": "discount", "codes": u.codes}))
        elif "price" in topics:
            out.append((M.ANSWER, {"topic": "price"}))
        if "online_value" in objections:
            ctx.raise_objection("online_value", text)
            out.append((M.OBJECTION, {"type": "online_value", "again": "online_value" in again}))
        if topics & {"availability", "matchmaking"}:
            await self._kb().refresh_live(self.commerce.client)
        if "matchmaking" in topics:
            out.append(self._matchmaking_part(ctx))
        if "recommend" in topics and ctx.tier_id:
            # "Bana hangi bilet uygun?": keşif sorusuyla karşılık verilmez, öneri doğrudan söylenir. Öneri cümlesi
            # onay gerektiren bilette uygunluk kuralını da içerir; aynı kural ayrıca yinelenmez.
            ctx.probed = ctx.recommended = True
            out.append((M.RECOMMEND, {}))
            topics.discard("eligibility")
        for topic in _ANSWER_TOPICS:
            if topic in topics:
                out.append((M.ANSWER, {"topic": topic}))
        for kind in ("think", "consult"):
            if kind in objections:
                ctx.raise_objection(kind, text)
                out.append((M.OBJECTION, {"type": kind}))
        unknown = "?" in text and not out and u.purchase == "none" and not u.wants_channel
        if unknown and allow_unknown:
            out.append((M.NOT_IN_RECORDS, {}))
        out = out[:2]
        # Model, bilinen konuların karşılamadığı bir soru da olduğunu söylüyorsa bu açıkça belirtilir:
        # soru yanıtsız bırakılmaz, uydurulmaz; "kayıtlarımda yok, iletebilirim" denir.
        if u.other_question and allow_unknown and out and u.purchase == "none" \
                and not any(move == M.NOT_IN_RECORDS for move, _ in out):
            out = out[:1] + [(M.NOT_IN_RECORDS, {"ask": False})]
        if any(move == M.ANSWER and p.get("topic") == "invoice" for move, p in out):
            # Fatura düzeni kayıtlarda yok: uydurulmaz, talep ekibe takip görevi olarak iletilir.
            reply.after.append({"do": "followup_task", "summary": f"Müşteri fatura düzenini sordu; kayıtlarda bilgi yok, "
                                                                  f"ekipten dönüş bekliyor. Müşterinin sözü: {text[:300]}"})
        # Fiyat itirazında bütçe biliniyorsa yeniden sorulmaz; fiyatın bütçeyle ilişkisi söylenir.
        if any(move == M.OBJECTION and p.get("type") == "price" and not p.get("again") for move, p in out):
            note = self._budget_part(ctx)
            if note:
                out.append(note)
        return out

    def _matchmaking_part(self, ctx: LeadContext) -> tuple[str, dict]:
        """Eşleştirme sorusuna yanıt: başvuru olduğunu söyler; bilet erişim veriyorsa açık slot için başvuru önerir."""
        kind = {"pass_founder": "investor_matchmaking", "pass_investor": "investor_matchmaking"}.get(ctx.tier_id or "")
        already = {m.get("slot_id") for m in ctx.matchmaking}
        slots = [s for s in self._kb().open_slots(kind) if s["slot_id"] not in already] if kind else []
        if not kind:
            return (M.MATCHMAKING, {"phase": "explain", "ask": False})
        if not slots:
            return (M.MATCHMAKING, {"phase": "full"})
        return (M.MATCHMAKING, {"phase": "explain", "slot_id": slots[0]["slot_id"]})

    def _budget_part(self, ctx: LeadContext) -> tuple[str, dict] | None:
        quote, budget = ctx.quote, ctx.budget_usd
        if not quote or budget is None:
            return None
        over = float(quote["final_price_usd"]) > float(budget)
        alt = fallback_tier(ctx.segment) if over else None
        return (M.BUDGET, {"over": over, "fallback": alt if alt != ctx.tier_id else None})

    async def _next_step(self, ctx: LeadContext) -> list[tuple[str, dict]]:
        if not ctx.selling:
            return []
        if not ctx.goal and not ctx.probed:
            return [(M.PROBE, {})]
        steps: list[tuple[str, dict]] = []
        if not ctx.recommended:
            steps.append((M.RECOMMEND, {}))
        quoted = await self.commerce.ensure_quote(ctx)
        if not quoted.ok:
            return steps + [(M.PROBLEM, {"kind": quoted.kind if quoted.kind in _PROBLEM_KINDS else "system"})]
        if quoted.kind == "order":
            return [(M.ORDER_RESULT, {})]
        if not ctx.price_presented:
            steps.append((M.PRICE, {}))
        note = self._budget_part(ctx)
        if note and note[1]["over"] and not ctx.budget_noted:
            return steps + [note]  # bütçeyi aşıyor: yer ayırmayı önermeden önce dürüstçe söylenir
        if not ctx.no_more_offers:
            steps.append((M.OFFER_HOLD, {}))
        return steps

    @staticmethod
    def _states_price(part: tuple[str, dict]) -> bool:
        move, params = part
        return (move == M.ANSWER and params.get("topic") in ("discount", "combine")) or (
            move == M.OBJECTION and params.get("type") == "price")

    @staticmethod
    def _statements(parts: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
        """İtiraz yanıtlarını soru cümlesi olmadan döndürür (ardından başka bir bölüm gelecekse)."""
        return [(m, {**p, "ask": False}) if m in (M.NO_GUARANTEE, M.OBJECTION, M.MATCHMAKING, M.NOT_IN_RECORDS) else (m, p)
                for m, p in parts]

    # ------------------------------------------------------------------ yazma ve doğrulama

    def _finish(
        self,
        ctx: LeadContext,
        channel: str,
        parts: list[tuple[str, dict]],
        reply: Reply,
        *,
        end: bool = False,
        disposition: str | None = None,
        force: bool = False,
    ) -> Reply:
        if ctx.lead_id in self.greeted_now:
            parts = [(m, {**p, "greeted": True}) if m == M.ANSWER and p.get("topic") == "who" else (m, p) for m, p in parts]
        if not force:
            parts = M.filter_legal(parts, ctx, channel)
        if parts and channel != "voice" and not ctx.greeted.get(channel) and not any(m in (M.GREET, "email") for m, _ in parts):
            # Bu kanaldaki ilk mesajımız: kimlik ve yapay zekâ beyanıyla başlar (müşteri bize önce yazmış olsa da).
            parts = [(M.GREET, {"short": True})] + parts
        parts = self._settle_ineligible(ctx, parts, reply)
        if not parts:
            return reply
        parts = self._statements(parts[:-1]) + [parts[-1]]  # yalnızca son bölüm soru sorabilir
        facts = T.Facts(self._kb(), ctx, channel, ctx.language)
        text = T.render(parts, facts)
        # Kanal uzunluk sınırını aşan tur kısaltılır: öneri cümlesi bir sonraki tura kalır.
        limit = LIMITS.get(channel, 700)
        if len(text) > limit and len(parts) > 1 and any(m == M.RECOMMEND for m, _ in parts):
            parts = [part for part in parts if part[0] != M.RECOMMEND]
            text = T.render(parts, facts)
        # Hâlâ uzunsa yalnızca müşterinin sorusuna verilen yanıt söylenir; teklif adımı sonraki tura kalır.
        sales = (M.PRICE, M.BUDGET, M.OFFER_HOLD)
        if len(text) > limit and parts[0][0] not in sales and any(m in sales for m, _ in parts):
            parts = [part for part in parts if part[0] not in sales]
            text = T.render(parts, facts)
        moves = [move for move, _ in parts]
        reply.core = text
        self._cores[(ctx.lead_id, channel)] = text
        polished = self._with_writer(ctx, channel, text, moves, facts, end)
        text = polished or self._with_ack(ctx, channel, text, moves, facts, end)
        reply = self._verified(ctx, channel, text, moves, facts, reply)
        reply.end, reply.disposition = end, disposition
        if reply.fallback:
            self._safe_reply(ctx, channel, facts, reply)
            return reply
        last_move, last_params = parts[-1]
        asked: dict[str, Any] | None = None
        for move, params in parts:
            if move == M.PROBE:
                ctx.probed = True
            elif move == M.RECOMMEND:
                ctx.recommended = True
            elif move in (M.PRICE, M.ASK_CONFIRM) or (move == M.OBJECTION and params.get("type") == "price") or (
                    move == M.ANSWER and params.get("topic") in ("price", "discount", "combine")):
                ctx.price_presented = bool(ctx.quote)
            if move == M.OFFER_HOLD:
                ctx.hold_offered = True
            if move == M.NOT_IN_RECORDS:
                # Yanıtlanamayan sorular birikir: müşteri "ikisini de iletin" derse hepsi göreve yazılır.
                asked = ctx.last_customer_text()[:300]
                if asked and asked not in (ctx.open_question or ""):
                    ctx.open_question = f"{ctx.open_question} | {asked}"[:600] if ctx.open_question else asked
            if move == M.NO_GUARANTEE:
                ctx.address_objection("investor_guarantee")
            if move == M.OBJECTION:
                ctx.address_objection(params.get("type", ""))
        if last_move == M.GREET and channel == "voice" and last_params.get("ask", True):
            asked = {"type": "bad_time"}
        elif last_move == M.ACK and last_params.get("kind") == "share_offer":
            asked = {"type": "share_offer"}
        elif last_move == M.CALLBACK and last_params.get("phase") != "noted":
            asked = {"type": "callback_time"}
        elif last_move == M.MATCHMAKING and last_params.get("slot_id") and last_params.get("ask", True):
            asked = {"type": "matchmaking_offer", "slot_id": last_params["slot_id"]}
        elif last_move == M.BUDGET and last_params.get("over"):
            ctx.budget_noted = True
            asked = {"type": "tier_choice", "fallback": last_params.get("fallback")} if last_params.get("fallback") else {"type": "check"}
        elif last_move in _ASKING and last_params.get("ask", True):
            asked = {"type": _ASKING[last_move]}
            if last_move == M.ASK_CONFIRM:
                asked["quote_id"] = (ctx.quote or {}).get("quote_id")
                ctx.price_changed_from = None
            elif last_move == M.NOT_IN_RECORDS:
                asked["question"] = ctx.last_customer_text()[:300]
            elif last_move == M.OBJECTION and last_params.get("type") == "schedule":
                asked["type"] = "schedule_check"
        ctx.set_pending(channel, asked)
        return reply

    def _settle_ineligible(self, ctx: LeadContext, parts: list[tuple[str, dict]], reply: Reply) -> list[tuple[str, dict]]:
        """Sunucu bir bilet için uygunluk koşulunun karşılanmadığını bildirdiyse turu tutarlı hale getirir.

        Aynı turda o bileti öneren, fiyatını söyleyen ya da yer ayırmayı teklif eden bölümler çıkarılır (yoksa
        "size uygun" ile "uygun değilsiniz" aynı mesajda söylenir). Bilet ilk kez reddediliyorsa ekibe takip
        görevi açılır ve müşterinin kayıttaki profiline uyan bilete dönülür; öyle bir bilet yoksa satış
        insana devredilir. Aynı bilet yeniden istenirse açıklama kısa haliyle verilir."""
        hits = [p for move, p in parts if move == M.PROBLEM and p.get("kind") == "not_eligible"]
        if not hits:
            return parts
        tier = hits[0].get("tier") or ctx.tier_id
        again = tier in ctx.blocked_tiers
        alt = recommend_tier(ctx.crm_segment)
        alt = alt if alt and alt != tier and alt not in ctx.blocked_tiers else None
        if not again:
            ctx.blocked_tiers.append(tier or "")
            reply.after.append({"do": "followup_task", "summary": (
                f"Müşteri {self._kb().tier_name(tier)} istedi; sunucu uygunluk koşulunun karşılanmadığını bildirdi. "
                f"Kayıttaki segment: {ctx.crm_segment or '-'}; müşterinin beyanı: {ctx.segment or '-'}. Ekipten değerlendirme gerekli.")})
        if ctx.tier_id == tier:
            if alt:
                ctx.tier_id, ctx.segment, ctx.segment_source = alt, ctx.crm_segment, "crm"
                ctx.quote = None
                ctx.recommended = ctx.price_presented = ctx.hold_offered = False
            elif not ctx.handoff:
                ctx.handoff = {"reason": "uygunluk koşulu karşılanmadı; satılabilecek başka bilet yok", "request": ""}
                reply.after.append({"do": "handoff"})
        drop = (M.RECOMMEND, M.PRICE, M.OFFER_HOLD, M.ASK_CONFIRM, M.BUDGET, M.PROBE, M.PROBLEM, M.NOT_IN_RECORDS)
        kept = [(move, p) for move, p in parts
                if move not in drop and not (move == M.ACK and p.get("kind") in ("segment", "share_offer"))]
        return kept + [(M.PROBLEM, {"kind": "not_eligible", "tier": tier, "again": again, "alt": None if again else alt})]

    def _with_writer(self, ctx: LeadContext, channel: str, text: str, moves: list[str], facts: T.Facts, end: bool) -> str | None:
        """Yazım katmanı açıksa şablon metnini modele toparlatır; sonuç her denetimden geçerse onu döndürür.

        Yalnızca müşterinin sorusuna, itirazına ya da beyanına verilen yanıtlarda çalışır. Onay sorusu, sipariş
        sonucu, sorun bildirimi, kapanış, devir ve e-posta gövdeleri her zaman şablondaki haliyle gider."""
        if self.writer is None or end or not moves or moves[0] not in _ACK_MOVES or "\n" in text:
            return None
        last = ctx.transcript[-1] if ctx.transcript else None
        if not last or last["speaker"] != "customer" or last["channel"] != channel or not ctx.greeted.get(channel):
            return None
        self._acks.pop((ctx.lead_id, channel), None)  # iki katman aynı turda üst üste binmez
        out = self.writer.rewrite(customer=last["text"], draft=text, lang=facts.lang, channel=channel)
        if not out:
            return None
        ok = accept_rewrite(text, out, facts.lang) and len(out) <= LIMITS.get(channel, 700) \
            and not verify(out, facts=facts, moves=moves)
        self.store.trace("writer" if ok else "writer_rejected", ctx.lead_id, {"channel": channel, "draft": text, "text": out})
        return out if ok else None

    def _with_ack(self, ctx: LeadContext, channel: str, text: str, moves: list[str], facts: T.Facts, end: bool) -> str:
        """Modelin yazdığı karşılama cümlesini yanıtın başına ekler; yalnızca her denetimden geçerse.

        Cümle bilgi taşıyamaz (``ack_ok``), birleşik metin doğrulayıcıdan ve uzunluk sınırından geçmelidir,
        daha önce söylenmiş olamaz. Herhangi biri tutmazsa şablon metni olduğu gibi gider."""
        ack = self._acks.pop((ctx.lead_id, channel), None)
        last = ctx.transcript[-1] if ctx.transcript else None
        if not ack or end or not moves or moves[0] not in _ACK_MOVES:
            return text
        if not last or last["speaker"] != "customer" or last["channel"] != channel or not ctx.greeted.get(channel):
            return text
        if fold(text).startswith(_ACK_OPENERS) or not ack_ok(ack, facts.lang, channel):
            return text
        if any(t["speaker"] == "agent" and ack in t["text"] for t in ctx.transcript):
            return text
        candidate = f"{ack.strip()} {text}"
        if len(candidate) > LIMITS.get(channel, 700) or verify(candidate, facts=facts, moves=moves):
            self.store.trace("ack_rejected", ctx.lead_id, {"channel": channel, "ack": ack})
            return text
        self.store.trace("ack", ctx.lead_id, {"channel": channel, "ack": ack})
        return candidate

    def _safe_reply(self, ctx: LeadContext, channel: str, facts: T.Facts, reply: Reply) -> None:
        """Son çare: metin doğrulayıcıdan geçmedi. Yanlış bir şey söylemek yerine olgu içermeyen
        güvenli bir yanıt verilir ve ekibe takip görevi açılır. Kanaldaki ilk mesaj engellendiyse
        (kimlik beyanı gerektiği için) hiçbir şey gönderilmez."""
        if not ctx.greeted.get(channel):
            return
        text = T.safe_fallback(facts)
        if verify(text, facts=facts, moves=[M.HANDOFF]):
            return
        reply.text = text
        ctx.add_turn(channel, "agent", text)
        ctx.touches[channel] = ctx.touches.get(channel, 0) + 1
        ctx.set_pending(channel, None)
        reply.after.append({"do": "followup_task", "summary": "Ajanın hazırladığı yanıt doğrulayıcıya takıldı; müşteriye "
                                                              "güvenli yanıt verildi. Ekipten dönüş gerekli."})
        self.store.trace("safe_fallback", ctx.lead_id, {"channel": channel, "text": text})

    def _verified(self, ctx: LeadContext, channel: str, text: str, moves: list[str], facts: T.Facts, reply: Reply) -> Reply:
        first = not ctx.greeted.get(channel)
        violations = verify(text, facts=facts, moves=moves, first_on_channel=first)
        reply.moves, reply.violations = moves, violations
        if violations:
            # Şablon çıktısında ihlal bir hatadır: metin gönderilmez, kayda geçer.
            self.store.trace("verifier_block", ctx.lead_id, {"channel": channel, "moves": moves, "text": text,
                                                             "violations": [asdict(v) for v in violations]})
            reply.text, reply.fallback = None, True
            return reply
        reply.text = text
        ctx.add_turn(channel, "agent", text)
        ctx.greeted[channel] = True
        ctx.touches[channel] = ctx.touches.get(channel, 0) + 1
        self.store.trace("reply", ctx.lead_id, {"channel": channel, "moves": moves, "text": text, "cards": facts.used})
        return reply
