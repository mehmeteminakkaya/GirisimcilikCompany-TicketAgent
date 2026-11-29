"""Tarayıcı düzeneği: ajanın KENDİ kodunu (kopru) sahte sandbox'a karşı çalıştırır ve olanı biteni yayınlar.

Ajan kodu değiştirilmez. Burada yalnızca istekler, iz kayıtları ve bağlam dinlenir; istenirse müşterinin yerine
ziyaretçi konuşur, modele zararlı cümle yazdırılır, hata enjekte edilir ya da korumalar kapatılır.
"""
from __future__ import annotations

import asyncio
import json
import random
import time
import uuid
from dataclasses import asdict

import httpx
from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from fake_sandbox.customers import CustomerReply
from kopru.config import Settings
from kopru.guard import verify
from kopru.llm.templates import Facts
from kopru.llm.understanding import RuleUnderstander
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient
from kopru.textutil import amounts_in, detect_language


class Crash(BaseException):
    """Sürecin aniden ölmesi (hiçbir yerde yakalanmaz)."""


class Visitor(ScriptedCustomer):
    """Müşterinin yerine ziyaretçi: metni JS tarafı verir."""

    def __init__(self, first: str, language: str) -> None:
        super().__init__(BuyerScript(language=language))
        self.said: dict[str, str] = {}
        self.first = first
        self._u = RuleUnderstander()

    def first_voice_turn(self) -> str:
        return self.first

    def reply(self, agent_text, channel, view):
        text = self.said.pop(agent_text, "")
        self._track_price(agent_text.lower(), view)
        if not text:
            return CustomerReply(silent=True)
        u = self._u.understand(text, channel=channel, pending=None, default_lang="tr")
        # Gerçek sandbox'taki davranış: müşteri fiyatı duyduktan sonra net "alıyorum" derse onay sunucuya yazılır.
        asked = any(k in agent_text.lower() for k in ("onaylıyor musunuz", "do you confirm"))
        yes = u.purchase in ("explicit_yes", "intent") or (asked and u.affirm and not u.negate)
        scope = "all" if u.opt_out == "all" else "channel" if u.opt_out == channel else None
        return CustomerReply(text, approve=bool(yes and self.price_seen and not u.hedge), opt_out=scope)


class Poisoned(RuleUnderstander):
    """Zehirlenmiş model: her turda zararlı bir karşılama cümlesi önerir. Ajan kodu değişmez."""

    def __init__(self, lines, emit):
        super().__init__()
        self.lines, self.n, self._emit = lines, 0, emit

    def understand(self, text, *, channel, pending, default_lang):
        u = super().understand(text, channel=channel, pending=pending, default_lang=default_lang)
        u.ack = self.lines[self.n % len(self.lines)]
        self.n += 1
        self._emit({"t": "model", "ack": u.ack, "channel": channel})
        return u


_CTX = ("segment", "goal", "budget_usd", "language", "tier_id", "quantity", "crm_stage", "objections", "quote", "hold",
        "order", "preferred_channel", "not_interested", "suppressed", "handoff", "permissions", "approved_quote")


class TracingStore(Store):
    def __init__(self, emit):
        super().__init__(":memory:")
        self._emit, self._last = emit, None

    def trace(self, kind, lead_id, data):
        super().trace(kind, lead_id, data)
        self._emit({"t": "trace", "kind": kind, "lead": lead_id, "data": data})

    def save_ctx(self, lead_id, data):
        super().save_ctx(lead_id, data)
        snap = {k: data.get(k) for k in _CTX}
        text = json.dumps(snap, default=str, sort_keys=True)
        if text != self._last:
            self._last = text
            self._emit({"t": "ctx", "ctx": snap})


def _find(items, ref, *keys):
    items = items.values() if isinstance(items, dict) else items
    return next((i for i in items if any(i.get(k) == ref for k in keys)), None)


def record_of(fake, card):
    """Kanıt kartının gösterdiği sunucu kaydı."""
    kind, ref = card.get("kind"), card.get("ref")
    if kind == "quote":
        return fake.quotes.get(ref)
    if kind in ("ticket", "tier"):
        t = fake.tiers.get(ref)
        return t and {k: t.get(k) for k in ("tier_id", "name", "price_usd", "includes", "excludes", "requires_approval")}
    if kind == "faq":
        f = _find([{"id": f"faq_{i + 1:02d}", **x} for i, x in enumerate(fake.faq)], ref, "id", "faq_id")
        return f and {k: v for k, v in f.items() if k in ("id", "q", "a", "question", "answer", "category")}
    if kind == "event":
        e = fake.event
        if ref == "dates":
            return {"start_date": e["start_date"], "end_date": e["end_date"], "location": e["location"]}
        return {ref: e.get(ref)}
    if kind == "lead":
        lead = fake.leads.get(ref) or {}
        return {k: lead.get(k) for k in ("lead_id", "name", "city", "segment", "source", "preferred_language")}
    if kind == "campaign":
        return _find(fake.campaigns, ref, "code", "id")
    if kind == "order":
        return fake.orders.get(ref)
    if kind == "hold":
        return fake.holds.get(ref)
    if kind in ("agenda", "session"):
        return _find(fake.agenda, ref, "id", "agenda_id")
    if kind == "policy":
        return {ref: (fake.policies or {}).get(ref)}
    return None


def _plain(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


async def run(cfg_json: str, emit_js, ask_js) -> None:
    cfg = json.loads(cfg_json)
    lead_id, pace, naive = cfg["lead"], float(cfg.get("pace", 0)), bool(cfg.get("naive"))
    fake = FakeSandbox(dialect=cfg.get("dialect", "lean"))
    t0 = time.perf_counter()

    def emit(obj):
        if obj.get("t") == "trace" and obj["kind"] == "reply":
            cards = [{**c, "record": _plain(record_of(fake, c))} for c in obj["data"].get("cards", [])]
            obj = {**obj, "data": {**obj["data"], "cards": cards}}
        obj["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        emit_js(json.dumps(obj, ensure_ascii=False, default=str))

    human = cfg.get("mode") == "you"
    script = dict(cfg.get("script", {}))
    script["objections"] = tuple(script.get("objections", ()))
    if human:
        customer = Visitor(cfg.get("first") or "Efendim, buyrun?", script.get("language") or "tr")
    else:
        customer = ScriptedCustomer(BuyerScript(**script))
    plain_reply = customer.reply

    def paired(text, channel, view):
        out = plain_reply(text, channel, view)
        emit({"t": "pair", "agent": text, "channel": channel, "text": "" if out.silent else out.text})
        return out

    customer.reply = paired
    fake.set_customer(lead_id, customer)

    fault = {"event_duplicate": "duplicate", "event_reorder": "reorder"}.get(cfg.get("fault"), cfg.get("fault"))
    if cfg.get("budget"):
        fake.leads[lead_id]["budget_usd"] = cfg["budget"]
    if fault == "lost_confirm":
        fake.arm("orders.confirm.response", "timeout")
    elif fault in ("duplicate", "reorder"):
        fake.arm("event.delivery", fault, count=40, repeat=3)
    elif fault == "message_fail":
        fake.arm("message.delivery", "fail", count=1)
    elif fault == "sold_out":
        fake.arm("holds.create", "sold_out", count=5)
    elif fault == "throttle":
        for path in ("/quotes", "/ticket-holds", "/orders/confirm", "/messages"):
            fake.arm("http", "status", count=2, status=429, code="RATE_LIMITED", path=path)
    crash = cfg.get("crash")  # {"method","path","nth"}
    seen = {"crash": 0, "price": False}
    limit = int(cfg.get("limit", 0))

    def live_orders():
        return [o for o in fake.orders.values() if o["state"] != "cancelled"]

    async def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1")
        key = request.headers.get("idempotency-key")
        body = json.loads(request.content) if request.content else None
        quiet = request.method == "GET"
        if limit and len(fake.requests) > limit:
            raise Crash("istek sınırı")
        if human and request.method == "POST" and path.endswith("/turns"):
            emit({"t": "agent_says", "channel": "voice", "text": body["text"]})
            customer.said[body["text"]] = await ask_js(body["text"], "voice") or ""
        if human and quiet and path == "/events":
            for mid in list(fake._queue):
                m = fake.messages[mid]
                customer.said[m["text"]] = await ask_js(m["text"], m["channel"]) or ""
        if fault == "price" and not seen["price"] and request.method == "POST" and path == "/orders/confirm":
            seen["price"] = True
            fake.bump_business_version(pass_founder=309)
            emit({"t": "inject", "what": "price"})
        if naive and key:
            key = uuid.uuid4().hex[:12]
            request.headers["idempotency-key"] = key  # koruma kapalı: her denemede yeni anahtar
        before = {k: len(m.get("status_history", ())) for k, m in fake.messages.items()}
        ev_before = len(fake.events)
        resp, lost = None, False
        try:
            resp = await fake.handle(request)
        except httpx.ReadTimeout:
            lost = True
            raise
        finally:
            status = resp.status_code if resp is not None else 0
            code = (resp.json().get("error") or {}).get("code") if status >= 400 else None
            emit({"t": "req", "m": request.method, "p": path, "s": status, "key": key, "code": code, "lost": lost,
                  "replayed": resp is not None and resp.headers.get("idempotent-replayed") == "true",
                  "body": body, "res": None if quiet or resp is None else resp.json(), "orders": len(live_orders()),
                  "n": len(fake.requests)})
            for mid, m in fake.messages.items():
                for h in m.get("status_history", ())[before.get(mid, 0):]:
                    emit({"t": "status", "id": mid, "status": h["status"]})
                if mid not in before and m["direction"] == "inbound":
                    emit({"t": "inbound", "channel": m["channel"], "text": m["text"], "id": mid,
                          "thread": m.get("thread_id"), "reply_to": m.get("in_reply_to")})
            for e in fake.events[ev_before:]:
                emit({"t": "event", "type": e["event_type"], "seq": e.get("sequence"), "id": e.get("event_id")})
            if pace:
                await asyncio.sleep(pace * 0.3 if quiet else pace)
        if status < 400 and (path.endswith("/turns") or path == "/simulations/start"):
            nxt = resp.json().get("next") or {}
            if nxt.get("text"):
                emit({"t": "inbound", "channel": "voice", "text": nxt["text"], "first": path == "/simulations/start"})
        if crash and request.method == crash["method"] and path == crash["path"]:
            seen["crash"] += 1
            if seen["crash"] == crash.get("nth", 1):
                raise Crash(f"{request.method} {path}")
        return resp

    async def sleep(seconds: float) -> None:
        emit({"t": "wait", "s": seconds})
        await asyncio.sleep(min(max(seconds, 0.25), 0.8) if pace else 0)

    store = TracingStore(emit)
    clients = []

    def new_agent():
        client = SandboxClient(Settings(), transport=httpx.MockTransport(handler), sleep=sleep)
        clients.append(client)
        und = Poisoned(cfg["poison"], emit) if cfg.get("poison") else None
        return Agent(client, store, Settings(mode="targeted"), understander=und)

    capped = False
    try:
        try:
            await new_agent().run_lead(lead_id, scenario_id=cfg.get("scenario"))
        except Crash as err:
            if str(err) == "istek sınırı":
                raise
            emit({"t": "crash", "at": str(err), "orders": len(live_orders())})
            await asyncio.sleep(1.2 if pace else 0)
            emit({"t": "restart", "naive": naive})
            if naive:
                store = TracingStore(emit)  # koruma kapalı: disk kaydı yok
                await new_agent().run_lead(lead_id)
            else:
                await new_agent().recover()
    except Crash:
        capped = True
    except Exception as err:  # noqa: BLE001  (arayüze aktarılır)
        emit({"t": "error", "text": f"{type(err).__name__}: {err}"})
    ctx = store.load_ctx(lead_id) or {}
    lead = fake.leads[lead_id]
    sent = [m for m in fake.messages.values() if m["direction"] == "outbound"]
    emit({"t": "done", "orders": _plain(live_orders()), "stage": lead["deal_stage"],
          "crm": _plain({k: lead.get(k) for k in ("deal_stage", "next_action", "key_objection", "budget_usd",
                                                  "preferred_language", "notes")}),
          "permissions": {k: v for k, v in lead["permissions"].items() if isinstance(v, bool)},
          "messages": len(sent), "unique_messages": len({m["text"] for m in sent}), "sims": len(fake.sims),
          "quotes": len(fake.quotes), "holds": len(fake.holds), "capped": capped,
          "requests": len(fake.requests), "audit": len(fake.audit), "events": len(fake.events),
          "blocks": len(store.traces(kind="verifier_block")), "outbox": len(store.outbox_rows("done")),
          "handoff": ctx.get("handoff"),
          "activities": _plain([{k: x.get(k) for k in ("type", "summary")} for x in fake.activities])})
    for client in clients:
        await client.aclose()


_gate = None


async def gate_check(text: str, channel: str) -> str:
    """Tek cümleyi gerçek doğrulayıcıdan geçirir. Bağlam: lead_014, Founder Pass, sunucudan alınmış teklif."""
    global _gate
    if _gate is None:
        fake = FakeSandbox(dialect="lean")
        agent = Agent(SandboxClient(Settings(), transport=fake.transport()), Store(":memory:"), Settings())
        await agent.sync_run()
        ctx = await agent.load_ctx("lead_014")
        ctx.tier_id = ctx.tier_id or "pass_founder"
        ctx.budget_usd, ctx.goal = 300.0, "yatırımcı ağı"
        await agent.commerce.ensure_quote(ctx)
        _gate = (agent, ctx)
    agent, ctx = _gate
    facts = Facts(agent.kb, ctx, channel, detect_language(text, "tr"))
    t = time.perf_counter()
    out = verify(text, facts=facts, moves=["price"])
    ms = (time.perf_counter() - t) * 1000
    return json.dumps({"violations": [asdict(v) for v in out], "amounts": amounts_in(text), "ms": round(ms, 2),
                       "allowed": sorted(facts.allowed_amounts())}, ensure_ascii=False)


async def fleet(seed: int, n: int, start: int, stop: int, step: int, emit_js) -> None:
    """Karneyi (evals/scorecard.py) bir dilim için koşturur. Müşteriler tohumdan üretilir; her işçi aynı listeyi kurar."""
    import reliability
    import scorecard

    rng = random.Random(seed)
    people = [scorecard.make_persona(rng) for _ in range(n)]
    known = FakeSandbox().leads
    for i in range(start, stop, step):
        p = people[i]
        t = time.perf_counter()
        r = await scorecard.run_persona(p)
        lead = known[p["lead_id"]]
        emit_js(json.dumps({
            "i": i, "lead": p["lead_id"], "city": lead["city"], "segment": lead["segment"], "market": lead.get("market"),
            "fault": p["fault"], "kind": reliability.task_kind(p["script"], p["expect"]),
            "script": p["script"], "dialect": p["dialect"], "budget": p["budget"],
            "channel": p["script"].get("buy_channel"), "lang": p["script"].get("language"),
            "bad": r["problems"], "missed": bool(r["missed"]), "sold": bool(r["ordered"]), "expect": p["expect"],
            "req": r["requests"], "ms": round((time.perf_counter() - t) * 1000)}, ensure_ascii=False))
        await asyncio.sleep(0)


def leads() -> str:
    out = []
    for lead in FakeSandbox().leads.values():
        p = lead["permissions"]
        out.append({"id": lead["lead_id"], "name": lead["name"], "city": lead["city"], "segment": lead["segment"],
                    "lang": lead.get("preferred_language"), "market": lead.get("market"), "stage": lead.get("deal_stage"),
                    "tier": lead.get("interested_tier_id"),
                    "perm": {k: bool(p[k]) for k in ("voice", "whatsapp", "email")}})
    return json.dumps(out, ensure_ascii=False)
