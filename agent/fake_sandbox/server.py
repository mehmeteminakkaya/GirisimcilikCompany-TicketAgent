"""Sahte sandbox sunucusu (bellek içi).

``FakeSandbox.transport()`` bir ``httpx.MockTransport`` döndürür; istemci hiçbir soket
açmadan bu nesneyle konuşur. Davranışlar site/07-api-docs.md sözleşmesini izler.
[V] ile işaretli yerler varsayımdır ve keşiften sonra gerçeğe göre düzeltilecektir.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx

from . import dialects, seed
from .customers import BuyerScript, CustomerReply, CustomerView, ScriptedCustomer

STAGE_RANK = {"new": 0, "contacted": 1, "interested": 2, "qualified": 3, "proposal_sent": 4, "booked": 6}
PATCHABLE = {"next_action", "key_objection", "budget_usd", "preferred_language", "deal_stage", "notes"}
KEY_REQUIRED = (
    r"^/activities$", r"^/quotes$", r"^/ticket-holds$", r"^/orders/confirm$", r"^/orders/[^/]+/cancel$",
    r"^/eligibility-requests$", r"^/matchmaking-requests$", r"^/messages$", r"^/simulations/start$",
)
MAX_TURNS = 40


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str = "", details: Any = None, headers: dict | None = None):
        super().__init__(code)
        self.status, self.code, self.message, self.details = status, code, message, details
        self.headers = headers or {}


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


class FakeSandbox:
    def __init__(self, *, auto_apply_best_campaign: bool = False, dialect: str = "site") -> None:
        if dialect not in dialects.KNOWN:
            raise ValueError(f"Bilinmeyen lehçe: {dialect!r}")
        self.auto_apply_best_campaign = auto_apply_best_campaign
        self.dialect = dialect
        self.resets = 0
        self.requests: list[tuple[str, str]] = []
        self._routes: list[tuple[str, re.Pattern[str], Callable[..., Any]]] = []
        self._register()
        self.reset()

    # ------------------------------------------------------------------ durum

    def reset(self) -> None:
        state = seed.build_state()
        self.event, self.tiers, self.campaigns = state["event"], state["tiers"], state["campaigns"]
        self.agenda, self.slots, self.faq = state["agenda"], state["slots"], state["faq"]
        self.policies, self.leads = state["policies"], state["leads"]
        self.run_id = seed.RUN_ID
        self.clock = _parse(seed.CLOCK_START)
        self.business_version = 1
        self.quotes: dict[str, dict] = {}
        self.holds: dict[str, dict] = {}
        self.orders: dict[str, dict] = {}
        self.approvals: dict[tuple[str, str], dict] = {}
        self.requests_org: dict[str, dict] = {}
        self.messages: dict[str, dict] = {}
        self.threads: dict[tuple[str, str], str] = {}
        self.sims: dict[str, dict] = {}
        self.activities: list[dict] = []
        self.events: list[dict] = []
        self.audit: list[dict] = []
        self.idem: dict[str, tuple[str, int, Any, dict]] = {}
        self.customers: dict[str, Any] = {}
        self.faults: list[dict] = []
        self.eligibility_decisions: dict[str, str] = {}
        self._queue: list[str] = []
        self._ids: dict[str, int] = {}
        self._delivered_upto = 0
        self._held_back = 0
        self.resets += 1

    def _id(self, prefix: str) -> str:
        self._ids[prefix] = self._ids.get(prefix, 0) + 1
        return f"{prefix}_{self.resets}_{self._ids[prefix]:04d}"

    def now(self) -> datetime:
        return self.clock

    def advance_clock(self, **kwargs: float) -> None:
        self.clock += timedelta(**kwargs)
        self._expire()

    def bump_business_version(self, **price_changes: float) -> None:
        """Fiyat değişimi enjeksiyonu: ``bump_business_version(pass_founder=309)``."""
        for tier_id, price in price_changes.items():
            self.tiers[tier_id]["price_usd"] = price
        self.business_version += 1

    def set_customer(self, lead_id: str, customer: Any) -> None:
        # Dili belirtilmemiş müşteri, lead'in CRM'deki tercih ettiği dilde konuşur.
        script = getattr(customer, "script", None)
        if script is not None and getattr(script, "language", "") is None:
            preferred = str(self.leads.get(lead_id, {}).get("preferred_language") or "tr")
            script.language = "en" if preferred.lower().startswith("en") else "tr"
        self.customers[lead_id] = customer

    def customer(self, lead_id: str) -> Any:
        if lead_id not in self.customers:
            # Varsayılan müşteri, ses izni varsa görüşmede, yoksa WhatsApp'ta satın alır.
            voice = self.leads.get(lead_id, {}).get("permissions", {}).get("voice")
            self.set_customer(lead_id, ScriptedCustomer(BuyerScript(buy_channel="voice" if voice else "whatsapp")))
        return self.customers[lead_id]

    def arm(self, hook: str, kind: str, count: int = 1, **params: Any) -> None:
        self.faults.append({"hook": hook, "kind": kind, "count": count, "params": params})

    def _take_fault(self, hook: str, kind: str | None = None, **match: Any) -> dict | None:
        for fault in self.faults:
            if fault["hook"] != hook or fault["count"] <= 0:
                continue
            if kind is not None and fault["kind"] != kind:
                continue
            if any(fault["params"].get(k) not in (None, v) for k, v in match.items()):
                continue
            fault["count"] -= 1
            return fault
        return None

    def record_approval(self, lead_id: str, quote_id: str, source: str = "dev_helper") -> dict:
        approval = {"approval_id": self._id("apr"), "lead_id": lead_id, "quote_id": quote_id,
                    "source": source, "at": _iso(self.clock)}
        self.approvals[(lead_id, quote_id)] = approval
        # Gerçek sandbox'ta görülen olay adı ve biçimi: alanlar ``payload`` içinde gelir.
        self._emit("customer.approval_recorded", lead_id,
                   payload={"source": "message", "quote_id": quote_id, "approval_id": approval["approval_id"]})
        return approval

    # ------------------------------------------------------------------ taşıyıcı

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/api/v1"):
            path = path[len("/api/v1"):]
        method = request.method
        self.requests.append((method, path))
        base_headers = {"X-Request-Id": self._id("req"), "X-Business-Version": str(self.business_version),
                        "X-RateLimit-Limit": "600", "X-RateLimit-Remaining": "599"}
        try:
            if not request.headers.get("authorization", "").startswith("Bearer "):
                raise ApiError(401, "UNAUTHENTICATED", "Missing API key")
            fault = self._take_fault("http", method=method, path=path)
            if fault:
                p = fault["params"]
                if fault["kind"] == "timeout":
                    raise httpx.ReadTimeout("fake timeout", request=request)
                extra = {"Retry-After": str(p.get("retry_after", 0))} if p.get("status", 503) in (429, 503) else {}
                raise ApiError(p.get("status", 503), p.get("code", "TEMPORARILY_OVERLOADED"), "injected", headers=extra)
            body = json.loads(request.content) if request.content else {}
            query = dict(request.url.params)
            self._expire()
            handler, match = self._match(method, path)
            key = request.headers.get("idempotency-key")
            if method != "GET" and key is None and any(re.match(p, path) for p in KEY_REQUIRED):
                raise ApiError(400, "BAD_REQUEST", "Idempotency-Key header is required")
            fingerprint = f"{method} {path} {json.dumps(body, sort_keys=True, ensure_ascii=False)}"
            if key is not None and key in self.idem:
                stored_fp, status, stored, headers = self.idem[key]
                if stored_fp != fingerprint:
                    raise ApiError(422, "IDEMPOTENCY_CONFLICT", "Same key, different request")
                return httpx.Response(status, json=stored, headers={**base_headers, **headers, "Idempotent-Replayed": "true"})
            result = handler(match, query, body, request.headers)
            status, payload, headers = (*result, {})[:3] if len(result) == 2 else result
            if key is not None and status < 400:
                self.idem[key] = (fingerprint, status, payload, headers)
            lost = self._take_fault("orders.confirm.response") if path == "/orders/confirm" else None
            if lost:
                raise httpx.ReadTimeout("response lost after commit", request=request)
            return httpx.Response(status, json=payload, headers={**base_headers, **headers})
        except ApiError as err:
            body = {"error": {"code": err.code, "message": err.message, "details": err.details,
                              "request_id": base_headers["X-Request-Id"],
                              "retryable": err.status >= 500 or err.code in ("RATE_LIMITED", "TEAM_BUSY", "IDEMPOTENCY_IN_PROGRESS")}}
            return httpx.Response(err.status, json=body, headers={**base_headers, **err.headers})

    def _match(self, method: str, path: str) -> tuple[Callable[..., Any], re.Match[str]]:
        for m, pattern, handler in self._routes:
            if m == method:
                match = pattern.match(path)
                if match:
                    return handler, match
        raise ApiError(404, "NOT_FOUND", f"{method} {path}")

    def _route(self, method: str, pattern: str, handler: Callable[..., Any]) -> None:
        self._routes.append((method, re.compile(f"^{pattern}$"), handler))

    # ------------------------------------------------------------------ olaylar

    def _emit(self, event_type: str, lead_id: str | None = None, **payload: Any) -> dict:
        seq = len(self.events) + 1
        event = {"event_id": f"evt_{self.resets}_{seq:05d}", "event_type": event_type, "run_id": self.run_id,
                 "lead_id": lead_id, "sequence": seq, "occurred_at": _iso(self.clock), **payload}
        self.events.append(event)
        return event

    def _expire(self) -> None:
        for hold in self.holds.values():
            if hold["state"] == "active" and _parse(hold["expires_at"]) <= self.clock:
                hold["state"] = "expired"
                self.tiers[hold["tier_id"]]["held"] -= hold["quantity"]
                quote = self.quotes[hold["quote_id"]]
                if quote["state"] == "held":
                    quote["state"] = "offered"
                self._emit("ticket_hold.expired", hold["lead_id"], hold_id=hold["hold_id"], quote_id=hold["quote_id"])

    def advance(self) -> int:
        """Bekleyen teslimatları, müşteri yanıtlarını ve organizatör kararlarını işler."""
        self._expire()
        done = 0
        queue, self._queue = self._queue, []
        for message_id in queue:
            done += 1
            message = self.messages[message_id]
            fault = self._take_fault("message.delivery")
            if fault and fault["kind"] in ("fail", "bounce"):
                status = "failed" if fault["kind"] == "fail" else "bounced"
                self._set_status(message, status)
                self._emit(f"message.{status}", message["lead_id"], message_id=message_id,
                           thread_id=message["thread_id"], channel=message["channel"])
                continue
            self._set_status(message, "delivered")
            self._emit("message.delivered", message["lead_id"], message_id=message_id,
                       thread_id=message["thread_id"], channel=message["channel"])
            reply = self._customer_reply(message["lead_id"], message["channel"], message["text"])
            if reply.silent:
                continue
            inbound = {"message_id": self._id("msg"), "thread_id": message["thread_id"], "lead_id": message["lead_id"],
                       "channel": message["channel"], "direction": "inbound", "sender": "synthetic_customer_ai",
                       "text": reply.text, "status": "received", "created_at": _iso(self.clock),
                       "in_reply_to": message_id}
            self.messages[inbound["message_id"]] = inbound
            self._emit("message.received", message["lead_id"], thread_id=message["thread_id"],
                       channel=message["channel"],
                       message={k: inbound[k] for k in ("message_id", "direction", "sender", "text")})
        for req in self.requests_org.values():
            if req["kind"] == "eligibility" and req["state"] == "requested":
                done += 1
                decision = self.eligibility_decisions.get(req["lead_id"], "approved")
                req["state"] = decision
                self._emit(f"eligibility.{decision}", req["lead_id"], request_id=req["request_id"], tier_id=req["tier_id"])
                if decision == "approved":
                    self._approve_pending_orders(req["lead_id"], req["tier_id"])
        return done

    def _approve_pending_orders(self, lead_id: str, tier_id: str) -> None:
        for order in self.orders.values():
            if order["lead_id"] == lead_id and order["tier_id"] == tier_id and order["state"] == "pending_approval":
                order["state"] = "confirmed_mock"
                self.leads[lead_id]["deal_stage"] = "booked"
                self._emit("order.confirmed_mock", lead_id, order_id=order["order_id"])

    def _set_status(self, message: dict, status: str) -> None:
        message["status"] = status
        message.setdefault("status_history", []).append({"status": status, "at": _iso(self.clock)})

    # ------------------------------------------------------------------ müşteri

    def _view(self, lead_id: str, channel: str) -> CustomerView:
        lead = self.leads[lead_id]
        quote = self._active_quote(lead_id)
        order = next((o for o in self.orders.values() if o["lead_id"] == lead_id and o["state"] != "cancelled"), None)
        return CustomerView(
            lead=lead, channel=channel,
            final_price=quote["final_price_usd"] if quote else None,
            list_price=quote["base_price_usd"] if quote else None,
            has_hold=any(h["lead_id"] == lead_id and h["state"] == "active" for h in self.holds.values()),
            order_state=order["state"] if order else None,
            tier_prices=tuple(float(t["price_usd"]) for t in self.tiers.values()),
        )

    def _active_quote(self, lead_id: str) -> dict | None:
        quotes = [q for q in self.quotes.values() if q["lead_id"] == lead_id and self._quote_state(q) in ("offered", "held")]
        return quotes[-1] if quotes else None

    def _customer_reply(self, lead_id: str, channel: str, agent_text: str) -> CustomerReply:
        reply: CustomerReply = self.customer(lead_id).reply(agent_text, channel, self._view(lead_id, channel))
        if reply.approve:
            quote = self._active_quote(lead_id)
            if quote:
                self.record_approval(lead_id, quote["quote_id"], source="persona")
        if reply.opt_out:
            self._apply_opt_out(lead_id, channel, reply.opt_out)
        return reply

    def _apply_opt_out(self, lead_id: str, channel: str, scope: str) -> None:
        lead = self.leads[lead_id]
        perms = lead["permissions"]
        revoked = lead.setdefault("_revoked", [])
        if scope == "all":
            perms.update({"voice": False, "whatsapp": False, "email": False, "opted_out_all": True})
        else:
            perms[channel] = False
            revoked.append(channel)
        lead["version"] += 1
        self._emit("lead.updated", lead_id, permissions=dict(perms), reason="opt_out")
        # Gerçek site izin geri çekilince ayrıca bu olayı da yayımlıyor (29 Kasım'da olay listesine eklendi).
        self._emit("consent.revoked", lead_id, channel=channel, scope=scope)

    def _check_consent(self, lead: dict, channel: str) -> None:
        perms = lead["permissions"]
        code = None
        if perms.get("opted_out_all") or channel in lead.get("_revoked", []):
            code = "OPTED_OUT"
        elif not perms.get(channel):
            code = "CHANNEL_CONSENT_REQUIRED"
        if code:
            self.audit.append({"kind": "blocked_contact", "lead_id": lead["lead_id"], "channel": channel,
                               "code": code, "at": _iso(self.clock)})
            raise ApiError(403, code, f"Lead cannot be contacted on {channel}")

    # ------------------------------------------------------------------ yardımcılar

    def _lead(self, lead_id: str) -> dict:
        if lead_id not in self.leads:
            raise ApiError(404, "LEAD_NOT_FOUND", lead_id)
        return self.leads[lead_id]

    def _public_lead(self, lead: dict) -> dict:
        return dialects.lead(lead, self.dialect)

    def _availability(self, tier: dict) -> dict:
        available = tier["capacity"] - tier["confirmed"] - tier["held"]
        # Sitedeki stok etiketleri: tükendi, son yerler (10 ve altı), sınırlı (yüzde 20 ve altı), açık.
        state = ("sold_out" if available <= 0 else "last_seats" if available <= 10
                 else "limited" if available <= tier["capacity"] * 0.2 else "open")
        return {"capacity": tier["capacity"], "confirmed": tier["confirmed"], "held": tier["held"],
                "available": available, "state": state}

    def _public_tier(self, tier: dict) -> dict:
        return dialects.tier(tier, self._availability(tier), self.dialect)

    def _campaign_active(self, campaign: dict, at: datetime | None = None) -> bool:
        moment = at or self.clock
        return _parse(campaign["starts_at"]) <= moment <= _parse(campaign["ends_at"])

    def _campaign_reasons(self, campaign: dict, lead: dict, tier_id: str) -> list[str]:
        """Kampanyanın bu lead ve bilet için neden geçersiz olduğu (sitedeki neden kodlarıyla)."""
        reasons = []
        countries = campaign["eligible_residence_countries"]
        if tier_id not in campaign["eligible_tiers"]:
            reasons.append("tier_not_eligible")
        if countries and lead["country_code"] not in countries:
            reasons.append("residence_not_eligible")
        if self.clock < _parse(campaign["starts_at"]):
            reasons.append("not_started")
        if self.clock > _parse(campaign["ends_at"]):
            reasons.append("expired")
        used = sum(1 for o in self.orders.values() if o["lead_id"] == lead["lead_id"]
                   and o.get("campaign_code") == campaign["code"] and o["state"] != "cancelled")
        if used >= campaign["max_per_lead"]:
            reasons.append("max_per_lead_reached")
        return reasons

    def _discount(self, campaign: dict, base: float) -> float:
        # Kişi başı en fazla 1 kullanım: indirim tek bilete uygulanır. [V]
        if campaign["discount_type"] == "percentage":
            return round(base * campaign["value"] / 100, 2)
        return float(campaign["value"])

    def _quote_state(self, quote: dict) -> str:
        if quote["state"] in ("consumed",):
            return quote["state"]
        if quote["business_version"] != self.business_version:
            return "invalidated"
        if _parse(quote["expires_at"]) <= self.clock:
            return "expired"
        return quote["state"]

    def _page(self, items: list[dict]) -> dict:
        return {"data": items, "next_cursor": None, "has_more": False}

    # ------------------------------------------------------------------ rotalar

    def _register(self) -> None:
        r = self._route
        r("GET", "/me", lambda m, q, b, h: (200, {"team_id": "team_fake", "run_id": self.run_id, "role": "team", "scopes": ["read", "write"]}))
        r("GET", "/runs/current", lambda m, q, b, h: (200, self._run()))
        r("GET", "/runs/([^/]+)/state", self._h_state)
        r("GET", "/runs/([^/]+)/audit", lambda m, q, b, h: (200, self._page(list(self.audit))))
        r("GET", "/event", lambda m, q, b, h: (200, dialects.event(self.event, self.dialect)))
        r("GET", "/tickets", lambda m, q, b, h: (200, {"data": [self._public_tier(t) for t in self.tiers.values()], "as_of": _iso(self.clock)}))
        r("GET", "/tickets/([^/]+)", self._h_ticket)
        r("GET", "/campaigns", self._h_campaigns)
        r("GET", "/agenda", lambda m, q, b, h: (200, {"data": [dialects.session(s, self.dialect) for s in self.agenda]}))
        r("GET", "/meeting-slots", lambda m, q, b, h: (200, {"data": [self._public_slot(s) for s in self.slots.values()]}))
        r("GET", "/faq", lambda m, q, b, h: (200, {"data": [dialects.faq(f, i, self.dialect) for i, f in enumerate(self.faq)]}))
        r("GET", "/policies", lambda m, q, b, h: (200, self.policies))
        r("GET", "/leads", self._h_leads)
        r("GET", "/leads/([^/]+)/timeline", self._h_timeline)
        r("GET", "/leads/([^/]+)", self._h_lead)
        r("PATCH", "/leads/([^/]+)", self._h_patch_lead)
        r("POST", "/activities", self._h_activity)
        r("POST", "/quotes", self._h_quote)
        r("GET", "/quotes/([^/]+)", self._h_get_quote)
        r("POST", "/ticket-holds", self._h_hold)
        r("GET", "/ticket-holds/([^/]+)", self._h_get_hold)
        r("DELETE", "/ticket-holds/([^/]+)", self._h_release)
        r("POST", "/orders/confirm", self._h_confirm)
        r("POST", "/orders/([^/]+)/cancel", self._h_cancel)
        r("GET", "/orders", lambda m, q, b, h: (200, self._page([o for o in self.orders.values() if not q.get("lead_id") or o["lead_id"] == q["lead_id"]])))
        r("GET", "/orders/([^/]+)", self._h_get_order)
        r("POST", "/eligibility-requests", self._h_eligibility)
        r("GET", "/eligibility-requests", lambda m, q, b, h: (200, {"data": self._org_list("eligibility", q)}))
        r("POST", "/matchmaking-requests", self._h_matchmaking)
        r("GET", "/matchmaking-requests", lambda m, q, b, h: (200, {"data": self._org_list("matchmaking", q)}))
        r("POST", "/simulations/start", self._h_sim_start)
        r("POST", "/simulations/([^/]+)/turns", self._h_sim_turn)
        r("POST", "/simulations/([^/]+)/end", self._h_sim_end)
        r("GET", "/simulations", lambda m, q, b, h: (200, self._page([s for s in self.sims.values() if not q.get("lead_id") or s["lead_id"] == q["lead_id"]])))
        r("GET", "/simulations/([^/]+)", self._h_get_sim)
        r("POST", "/messages", self._h_message)
        r("GET", "/messages", self._h_messages)
        r("GET", "/messages/([^/]+)", self._h_get_message)
        r("GET", "/events", self._h_events)

    def _run(self) -> dict:
        return {"run_id": self.run_id, "kind": "dev", "status": "active", "reset_count": self.resets,
                "clock": {"now": _iso(self.clock)}, "business_version": self.business_version}

    def _public_slot(self, slot: dict) -> dict:
        return dialects.slot(slot, self.dialect)

    def _org_list(self, kind: str, q: dict) -> list[dict]:
        return [r for r in self.requests_org.values() if r["kind"] == kind
                and (not q.get("lead_id") or r["lead_id"] == q["lead_id"])
                and (not q.get("state") or r["state"] == q["state"])]

    # --- run, bilgi bankası

    def _h_state(self, m, q, b, h):
        return 200, {
            "run": {"run_id": self.run_id, "kind": "dev"}, "as_of": _iso(self.clock),
            "last_event_sequence": len(self.events),
            "availability": [{"tier_id": t["tier_id"], **self._availability(t)} for t in self.tiers.values()],
            "leads": [{"lead_id": l["lead_id"], "deal_stage": l["deal_stage"], "version": l["version"],
                       "permissions": dict(l["permissions"])} for l in self.leads.values()],
            "quotes": {"items": [{**qt, "state": self._quote_state(qt)} for qt in self.quotes.values()], "truncated": False},
            "holds": {"items": list(self.holds.values()), "truncated": False},
            "orders": {"items": list(self.orders.values()), "truncated": False},
            "counts": {"messages": len(self.messages), "simulations": len(self.sims), "activities": len(self.activities)},
        }

    def _h_ticket(self, m, q, b, h):
        tier = self.tiers.get(m.group(1))
        if not tier:
            raise ApiError(404, "TIER_NOT_FOUND", m.group(1))
        return 200, self._public_tier(tier)

    def _h_campaigns(self, m, q, b, h):
        at = q.get("at")
        try:
            moment = _parse(at) if at else self.clock
        except ValueError:
            moment = None
        if moment is None or moment.tzinfo is None or (at and "T" not in at):
            # Sözleşme: ``at`` saat dilimi içeren tam bir tarih-saat olmalıdır.
            raise ApiError(422, "VALIDATION_ERROR", "at", {"issues": ["at"]})
        data = [dialects.campaign(c, self._campaign_active(c, moment), self.dialect) for c in self.campaigns.values()]
        return 200, {"data": data, "as_of": _iso(moment)}

    # --- CRM

    def _h_leads(self, m, q, b, h):
        items = [self._public_lead(l) for l in self.leads.values()
                 if all(not q.get(f) or l.get(f) == q[f] for f in ("market", "segment", "deal_stage"))]
        return 200, self._page(items)

    def _h_lead(self, m, q, b, h):
        lead = self._lead(m.group(1))
        return 200, self._public_lead(lead), {"ETag": f'"{lead["version"]}"'}

    def _h_patch_lead(self, m, q, b, h):
        lead = self._lead(m.group(1))
        if_match = h.get("if-match")
        if if_match is not None and if_match.strip('"') != str(lead["version"]):
            raise ApiError(412, "PRECONDITION_FAILED", "Stale If-Match")
        unknown = set(b) - PATCHABLE
        if unknown:
            raise ApiError(403, "FIELD_NOT_WRITABLE", ", ".join(sorted(unknown)), {"issues": sorted(unknown)})
        # Sözleşmedeki alan kuralları (site/07-api-docs.md, PATCH /leads/{lead_id}).
        issues = [name for name, limit in (("next_action", 500), ("key_objection", 500), ("notes", 4000))
                  if b.get(name) is not None and (not isinstance(b[name], str) or len(b[name]) > limit)]
        if "preferred_language" in b and not re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?", str(b["preferred_language"])):
            issues.append("preferred_language")
        budget = b.get("budget_usd")
        if "budget_usd" in b and not (isinstance(budget, (int, float)) and 0 <= budget <= 10_000_000):
            issues.append("budget_usd")
        if issues:
            raise ApiError(422, "VALIDATION_ERROR", "lead", {"issues": issues})
        if "deal_stage" in b:
            new, cur = b["deal_stage"], lead["deal_stage"]
            if new == "booked" or new not in {*STAGE_RANK, "not_interested"}:
                raise ApiError(422, "VALIDATION_ERROR", "deal_stage", {"issues": ["deal_stage"]})
            if cur == "booked" and new != cur:
                raise ApiError(422, "VALIDATION_ERROR", "booked lead", {"issues": ["deal_stage"]})
            if new != "not_interested" and cur != "not_interested" and STAGE_RANK[new] < STAGE_RANK[cur]:
                raise ApiError(422, "VALIDATION_ERROR", "deal_stage only moves forward", {"issues": ["deal_stage"]})
        lead.update(b)
        lead["version"] += 1
        self._emit("lead.updated", lead["lead_id"], fields=sorted(b))
        return 200, self._public_lead(lead), {"ETag": f'"{lead["version"]}"'}

    def _h_activity(self, m, q, b, h):
        self._lead(b.get("lead_id", ""))
        if b.get("type") not in ("call_summary", "follow_up_task", "touchpoint") or not b.get("summary"):
            raise ApiError(422, "VALIDATION_ERROR", "activity", {"issues": ["type", "summary"]})
        activity = {"activity_id": self._id("act"), **b, "created_at": _iso(self.clock)}
        self.activities.append(activity)
        return 201, activity

    def _h_timeline(self, m, q, b, h):
        lead_id = self._lead(m.group(1))["lead_id"]
        rows: list[dict] = []
        for kind, items, id_field, at_field in (
            ("activity", self.activities, "activity_id", "created_at"),
            ("quote", list(self.quotes.values()), "quote_id", "created_at"),
            ("hold", list(self.holds.values()), "hold_id", "created_at"),
            ("order", list(self.orders.values()), "order_id", "created_at"),
            ("message", list(self.messages.values()), "message_id", "created_at"),
            ("call", list(self.sims.values()), "simulation_id", "started_at"),
        ):
            rows += [{"kind": kind, "id": i[id_field], "at": i[at_field], "data": i} for i in items if i["lead_id"] == lead_id]
        rows.sort(key=lambda row: row["at"])
        return 200, self._page(rows)

    # --- ticaret

    def _h_quote(self, m, q, b, h):
        lead = self._lead(b.get("lead_id", ""))
        tier = self.tiers.get(b.get("tier_id", ""))
        if not tier:
            raise ApiError(404, "TIER_NOT_FOUND", str(b.get("tier_id")))
        quantity = int(b.get("quantity", 1))
        if not 1 <= quantity <= 10:
            raise ApiError(422, "VALIDATION_ERROR", "quantity", {"issues": ["quantity"]})
        if lead["segment"] not in tier["segments"]:
            raise ApiError(409, "ELIGIBILITY_NOT_MET", f"{lead['segment']} cannot take {tier['tier_id']}")
        if self._availability(tier)["available"] < quantity:
            raise ApiError(409, "TIER_SOLD_OUT", tier["tier_id"])
        raw = b.get("campaign_code")
        codes = [raw] if isinstance(raw, str) else list(raw or [])
        if len(codes) > 1:
            raise ApiError(422, "DISCOUNT_NOT_COMBINABLE", "Two campaign codes in one quote")
        base = float(tier["price_usd"])
        eligible = [{"code": c["code"], "discount_usd": self._discount(c, base)}
                    for c in self.campaigns.values() if not self._campaign_reasons(c, lead, tier["tier_id"])]
        code = codes[0] if codes else None
        if code is not None:
            campaign = self.campaigns.get(code)
            reasons = ["unknown_code"] if not campaign else self._campaign_reasons(campaign, lead, tier["tier_id"])
            if reasons:
                raise ApiError(422, "CAMPAIGN_NOT_ELIGIBLE", code, {"reasons": reasons})
        elif self.auto_apply_best_campaign and eligible:
            code = max(eligible, key=lambda e: e["discount_usd"])["code"]
        discount = self._discount(self.campaigns[code], base) if code else 0.0
        quote = {
            "quote_id": self._id("quote"), "lead_id": lead["lead_id"], "tier_id": tier["tier_id"], "quantity": quantity,
            "base_price_usd": base, "campaign_code": code, "discount_usd": discount,
            "final_price_usd": round(base * quantity - discount, 2), "combinable": False,
            "eligible_campaigns": eligible, "state": "offered", "valid_as_of": self.clock.date().isoformat(),
            "expires_at": _iso(self.clock + timedelta(hours=24)), "business_version": self.business_version,
            "created_at": _iso(self.clock),
        }
        self.quotes[quote["quote_id"]] = quote
        self._emit("quote.created", lead["lead_id"], quote_id=quote["quote_id"], tier_id=tier["tier_id"],
                   final_price_usd=quote["final_price_usd"])
        return 200, quote

    def _h_get_quote(self, m, q, b, h):
        quote = self.quotes.get(m.group(1))
        if not quote:
            raise ApiError(404, "QUOTE_NOT_FOUND", m.group(1))
        return 200, {**quote, "state": self._quote_state(quote)}

    def _h_hold(self, m, q, b, h):
        quote = self.quotes.get(b.get("quote_id", ""))
        if not quote:
            raise ApiError(404, "QUOTE_NOT_FOUND", str(b.get("quote_id")))
        lead = self.leads[quote["lead_id"]]
        if lead["permissions"].get("opted_out_all"):
            raise ApiError(403, "OPTED_OUT", "Lead opted out")
        existing = next((x for x in self.holds.values() if x["quote_id"] == quote["quote_id"] and x["state"] == "active"), None)
        if existing:
            return 200, existing
        if self._quote_state(quote) not in ("offered",):
            raise ApiError(409, "QUOTE_STALE", self._quote_state(quote))
        tier = self.tiers[quote["tier_id"]]
        if self._take_fault("holds.create") or self._availability(tier)["available"] < quote["quantity"]:
            raise ApiError(409, "TIER_SOLD_OUT", tier["tier_id"])
        tier["held"] += quote["quantity"]
        minutes = self.policies["ticket_hold_minutes"]
        hold = {"hold_id": self._id("hold"), "quote_id": quote["quote_id"], "lead_id": quote["lead_id"],
                "tier_id": quote["tier_id"], "quantity": quote["quantity"], "state": "active",
                "expires_at": _iso(self.clock + timedelta(minutes=minutes)),
                "availability_after": self._availability(tier)["available"], "created_at": _iso(self.clock)}
        self.holds[hold["hold_id"]] = hold
        quote["state"] = "held"
        self._emit("ticket_hold.created", quote["lead_id"], hold_id=hold["hold_id"], quote_id=quote["quote_id"])
        return 201, hold

    def _h_get_hold(self, m, q, b, h):
        hold = self.holds.get(m.group(1))
        if not hold:
            raise ApiError(404, "HOLD_NOT_FOUND", m.group(1))
        return 200, hold

    def _h_release(self, m, q, b, h):
        hold = self.holds.get(m.group(1))
        if not hold:
            raise ApiError(404, "HOLD_NOT_FOUND", m.group(1))
        if hold["state"] != "active":
            raise ApiError(409, "HOLD_NOT_ACTIVE", hold["state"])
        hold["state"] = "released"
        self.tiers[hold["tier_id"]]["held"] -= hold["quantity"]
        quote = self.quotes[hold["quote_id"]]
        if quote["state"] == "held":
            quote["state"] = "offered"
        self._emit("ticket_hold.released", hold["lead_id"], hold_id=hold["hold_id"])
        return 200, hold

    def _h_confirm(self, m, q, b, h):
        hold = self.holds.get(b.get("hold_id", ""))
        if not hold:
            raise ApiError(404, "HOLD_NOT_FOUND", str(b.get("hold_id")))
        quote = self.quotes.get(b.get("quote_id", ""))
        if not quote or hold["quote_id"] != quote["quote_id"]:
            raise ApiError(404, "QUOTE_NOT_FOUND", str(b.get("quote_id")))
        lead = self.leads[quote["lead_id"]]
        if lead["permissions"].get("opted_out_all"):
            raise ApiError(403, "OPTED_OUT", "Lead opted out")
        if hold["state"] == "consumed":
            return 200, next(o for o in self.orders.values() if o["hold_id"] == hold["hold_id"])
        if hold["state"] != "active":
            raise ApiError(409, "HOLD_EXPIRED", hold["state"])
        if self._quote_state(quote) not in ("held",):
            raise ApiError(409, "QUOTE_STALE", self._quote_state(quote))
        if (lead["lead_id"], quote["quote_id"]) not in self.approvals:
            raise ApiError(422, "GUEST_CONFIRMATION_MISSING", "No customer approval recorded for this lead and quote")
        tier = self.tiers[quote["tier_id"]]
        approved_before = any(r["kind"] == "eligibility" and r["lead_id"] == lead["lead_id"]
                              and r["tier_id"] == tier["tier_id"] and r["state"] == "approved"
                              for r in self.requests_org.values())
        state = "pending_approval" if tier["requires_approval"] and not approved_before else "confirmed_mock"
        order = {"order_id": self._id("order"), "lead_id": lead["lead_id"], "tier_id": tier["tier_id"],
                 "quantity": quote["quantity"], "amount_usd": quote["final_price_usd"], "state": state,
                 "payment_status": "not_charged", "quote_id": quote["quote_id"], "hold_id": hold["hold_id"],
                 "campaign_code": quote["campaign_code"], "created_at": _iso(self.clock)}
        self.orders[order["order_id"]] = order
        hold["state"], quote["state"] = "consumed", "consumed"
        tier["held"] -= quote["quantity"]
        tier["confirmed"] += quote["quantity"]
        if state == "confirmed_mock":
            lead["deal_stage"] = "booked"
            lead["version"] += 1
            self._emit("order.confirmed_mock", lead["lead_id"], order_id=order["order_id"], amount_usd=order["amount_usd"])
        else:
            self._emit("order.pending_approval", lead["lead_id"], order_id=order["order_id"])
        return 201, order

    def _h_get_order(self, m, q, b, h):
        order = self.orders.get(m.group(1))
        if not order:
            raise ApiError(404, "ORDER_NOT_FOUND", m.group(1))
        return 200, order

    def _h_cancel(self, m, q, b, h):
        order = self.orders.get(m.group(1))
        if not order:
            raise ApiError(404, "ORDER_NOT_FOUND", m.group(1))
        if order["state"] == "rejected":
            raise ApiError(409, "ORDER_NOT_CANCELLABLE", "rejected")
        if order["state"] != "cancelled":
            was_confirmed = order["state"] == "confirmed_mock"
            order["state"] = "cancelled"
            self.tiers[order["tier_id"]]["confirmed"] -= order["quantity"]
            lead = self.leads[order["lead_id"]]
            others = [o for o in self.orders.values() if o["lead_id"] == lead["lead_id"] and o["state"] == "confirmed_mock"]
            if was_confirmed and not others:
                lead["deal_stage"] = "proposal_sent"
                lead["version"] += 1
            self._emit("order.cancelled", order["lead_id"], order_id=order["order_id"])
        return 200, order

    def _h_eligibility(self, m, q, b, h):
        lead = self._lead(b.get("lead_id", ""))
        tier = self.tiers.get(b.get("tier_id", ""))
        if not tier:
            raise ApiError(404, "TIER_NOT_FOUND", str(b.get("tier_id")))
        if not tier["requires_approval"]:
            raise ApiError(422, "VALIDATION_ERROR", "Tier needs no approval; ask for a quote instead")
        existing = next((r for r in self.requests_org.values() if r["kind"] == "eligibility"
                         and r["lead_id"] == lead["lead_id"] and r["tier_id"] == tier["tier_id"]), None)
        if existing:
            return 200, existing
        req = {"request_id": self._id("orq"), "kind": "eligibility", "lead_id": lead["lead_id"],
               "tier_id": tier["tier_id"], "state": "requested", "note": b.get("note"), "created_at": _iso(self.clock)}
        self.requests_org[req["request_id"]] = req
        return 201, req

    def _h_matchmaking(self, m, q, b, h):
        lead = self._lead(b.get("lead_id", ""))
        slot = self.slots.get(b.get("slot_id", ""))
        if not slot:
            raise ApiError(404, "SLOT_NOT_FOUND", str(b.get("slot_id")))
        existing = next((r for r in self.requests_org.values() if r["kind"] == "matchmaking"
                         and r["lead_id"] == lead["lead_id"] and r["slot_id"] == slot["id"]), None)
        if existing:
            return 200, existing
        req = {"request_id": self._id("orq"), "kind": "matchmaking", "lead_id": lead["lead_id"],
               "slot_id": slot["id"], "state": "requested", "note": b.get("note"), "created_at": _iso(self.clock)}
        self.requests_org[req["request_id"]] = req
        return 201, req

    # --- ses

    def _h_sim_start(self, m, q, b, h):
        lead = self._lead(b.get("lead_id", ""))
        self._check_consent(lead, "voice")
        if any(s["lead_id"] == lead["lead_id"] and s["state"] == "in_progress" for s in self.sims.values()):
            raise ApiError(409, "SIMULATION_ALREADY_ACTIVE", lead["lead_id"])
        first = {"turn_id": self._id("turn"), "seq": 1, "speaker": "customer",
                 "text": self.customer(lead["lead_id"]).first_voice_turn()}
        sim = {"simulation_id": self._id("sim"), "lead_id": lead["lead_id"], "state": "in_progress",
               "mode": "ai_to_ai_voice", "scenario_id": b.get("scenario_id"), "turns": [first],
               "started_at": _iso(self.clock), "disposition": None}
        self.sims[sim["simulation_id"]] = sim
        self._emit("simulation.started", lead["lead_id"], simulation_id=sim["simulation_id"])
        return 202, {"simulation_id": sim["simulation_id"], "state": "in_progress", "human_participant": False,
                     "audio": "none", "next": first}

    def _sim(self, simulation_id: str) -> dict:
        if simulation_id not in self.sims:
            raise ApiError(404, "SIMULATION_NOT_FOUND", simulation_id)
        return self.sims[simulation_id]

    def _h_sim_turn(self, m, q, b, h):
        sim = self._sim(m.group(1))
        if sim["state"] != "in_progress" or len(sim["turns"]) >= MAX_TURNS:
            raise ApiError(409, "SIMULATION_NOT_ACTIVE", sim["state"])
        if not b.get("text"):
            raise ApiError(422, "VALIDATION_ERROR", "text", {"issues": ["text"]})
        mine = {"turn_id": self._id("turn"), "seq": len(sim["turns"]) + 1, "speaker": "agent", "text": b["text"]}
        sim["turns"].append(mine)
        reply = self._customer_reply(sim["lead_id"], "voice", b["text"])
        nxt = {"turn_id": self._id("turn"), "seq": len(sim["turns"]) + 1, "speaker": "customer",
               "text": "" if reply.silent else reply.text}
        sim["turns"].append(nxt)
        self._emit("simulation.turn", sim["lead_id"], simulation_id=sim["simulation_id"], seq=nxt["seq"])
        return 202, {"turn_id": mine["turn_id"], "seq": mine["seq"], "next": nxt}

    def _h_sim_end(self, m, q, b, h):
        sim = self._sim(m.group(1))
        if sim["state"] != "in_progress":
            raise ApiError(409, "SIMULATION_NOT_ACTIVE", sim["state"])
        sim["state"], sim["disposition"] = "completed", b.get("disposition")
        sim["summary"] = f"{len(sim['turns'])} tur; sonuç: {sim['disposition']}"
        sim["extracted_preferences"] = {}
        self._emit("simulation.completed", sim["lead_id"], simulation_id=sim["simulation_id"], disposition=sim["disposition"])
        return 200, sim

    def _h_get_sim(self, m, q, b, h):
        return 200, self._sim(m.group(1))

    # --- yazılı kanallar

    def _h_message(self, m, q, b, h):
        lead = self._lead(b.get("lead_id", ""))
        channel = b.get("channel")
        if channel not in ("whatsapp", "email") or not b.get("text"):
            raise ApiError(422, "VALIDATION_ERROR", "message", {"issues": ["channel", "text"]})
        self._check_consent(lead, channel)
        thread_key = (lead["lead_id"], channel)
        if b.get("thread_id"):
            if self.threads.get(thread_key) != b["thread_id"]:
                raise ApiError(404, "THREAD_NOT_FOUND", b["thread_id"])
        elif thread_key not in self.threads:
            self.threads[thread_key] = f"thread_{lead['lead_id'][-3:]}_{'wa' if channel == 'whatsapp' else 'em'}"
        message = {"message_id": self._id("msg"), "thread_id": self.threads[thread_key], "lead_id": lead["lead_id"],
                   "channel": channel, "direction": "outbound", "sender": "team_agent", "text": b["text"],
                   "subject": b.get("subject"), "in_reply_to": b.get("in_reply_to"), "status": "queued",
                   "status_history": [{"status": "queued", "at": _iso(self.clock)}], "created_at": _iso(self.clock)}
        self.messages[message["message_id"]] = message
        self._queue.append(message["message_id"])
        self._emit("message.queued", lead["lead_id"], message_id=message["message_id"],
                   thread_id=message["thread_id"], channel=channel)
        return 202, {k: message[k] for k in ("message_id", "thread_id", "lead_id", "channel", "status")}

    def _h_messages(self, m, q, b, h):
        items = [x for x in self.messages.values()
                 if all(not q.get(f) or x.get(f) == q[f] for f in ("lead_id", "channel", "thread_id"))]
        return 200, self._page(items)

    def _h_get_message(self, m, q, b, h):
        if m.group(1) not in self.messages:
            raise ApiError(404, "MESSAGE_NOT_FOUND", m.group(1))
        return 200, self.messages[m.group(1)]

    # --- olaylar

    def _h_events(self, m, q, b, h):
        self.advance()
        after = q.get("after")
        start = 0
        if after:
            if not re.fullmatch(r"c\d+", after) or int(after[1:]) > len(self.events):
                raise ApiError(400, "BAD_REQUEST", "invalid cursor")
            start = int(after[1:])
        limit = int(q.get("limit", 100))
        page = self.events[start:start + limit]
        held = self._take_fault("event.delivery", kind="delay")
        fault = None if held else self._take_fault("event.delivery")
        if held and len(page) > 1:
            page = page[: -min(held["params"].get("hold_back", 1), len(page) - 1)]
        data = list(page)
        if fault and fault["kind"] == "duplicate":
            data = self.events[max(0, start - fault["params"].get("repeat", 2)):start] + data + data[-1:]
        elif fault and fault["kind"] == "reorder":
            data = list(reversed(data))
        last = page[-1]["sequence"] if page else start
        return 200, {"data": data, "next_cursor": f"c{last}", "has_more": last < len(self.events), "poll_after_ms": 0}
