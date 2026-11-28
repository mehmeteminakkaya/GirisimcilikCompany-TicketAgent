"""Ticaret akışları: quote, hold, açık onay sonrası confirm (plan/EK-A, F1–F3, F8).

Güvenceler:
- Fiyat yalnızca quote yanıtından gelir; tek kampanya kodu gönderilir.
- Lead başına tek sipariş: confirm öncesi ve sonrası sunucudaki siparişlere bakılır.
- Her adımın anahtarı adımdan türetilir; yanıt kaybolursa aynı anahtarla tekrar denenir.
- Sipariş sunucuda görülmeden başarı bildirilmez.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from ..kb import KnowledgeBase
from ..runtime.effects import Effects
from ..sandbox.client import SandboxClient
from ..sandbox.errors import SandboxError, SandboxUnavailable
from . import keys
from .context import LeadContext


@dataclass
class Outcome:
    ok: bool
    kind: str  # quote | hold | order | sold_out | not_eligible | reconfirm | confirm_missing | system | suppressed
    data: dict[str, Any] | None = None


def _active(orders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [o for o in orders if o.get("state") not in ("cancelled", "rejected")]


class Commerce:
    def __init__(
        self,
        client: SandboxClient,
        effects: Effects,
        kb: Callable[[], KnowledgeBase],
        run_key: Callable[[], str],
        today: Callable[[], str],
    ) -> None:
        self.client, self.effects = client, effects
        self._kb, self._run_key, self._today = kb, run_key, today

    def _trace(self, ctx: LeadContext, what: str, **data: Any) -> None:
        self.effects.store.trace("commerce", ctx.lead_id, {"what": what, **data})

    # ------------------------------------------------------------------ quote

    async def ensure_quote(self, ctx: LeadContext) -> Outcome:
        if ctx.order:
            return Outcome(True, "order", ctx.order)
        if not ctx.tier_id:
            return Outcome(False, "system")
        if ctx.quote and str(ctx.quote.get("business_version")) == str(self.client.business_version or ctx.quote.get("business_version")):
            if int(ctx.quote.get("quantity", 1)) == ctx.quantity and ctx.quote.get("tier_id") == ctx.tier_id:
                return Outcome(True, "quote", ctx.quote)
        previous = ctx.quote
        if previous:
            ctx.quote_gen += 1
            ctx.hold = None
        kb = self._kb()
        candidates = [c["code"] for c in kb.candidate_campaigns(ctx.country_code, ctx.tier_id, self._today())]
        tried: set[str | None] = set()
        queue: list[str | None] = [*candidates, None]
        while queue:
            code = queue.pop(0)
            if code in tried:
                continue
            tried.add(code)
            key = keys.quote_key(self._run_key(), ctx.lead_id, ctx.tier_id, ctx.quantity, code,
                                 self.client.business_version, ctx.quote_gen)
            body = {"tier_id": ctx.tier_id, "quantity": ctx.quantity, "campaign_code": code}
            try:
                quote = await self.effects.run(
                    key, ctx.lead_id, "quote", body,
                    lambda p, key=key: self.client.create_quote(
                        ctx.lead_id, p["tier_id"], key=key, quantity=p["quantity"], campaign_code=p["campaign_code"]),
                )
            except SandboxError as err:
                if err.code == "CAMPAIGN_NOT_ELIGIBLE":
                    self._trace(ctx, "campaign_rejected", code=code, reasons=err.details)
                    continue
                if err.code == "ELIGIBILITY_NOT_MET":
                    return Outcome(False, "not_eligible")
                if err.code == "TIER_SOLD_OUT":
                    return Outcome(False, "sold_out")
                if err.is_consent:
                    ctx.suppress("all", f"server_{err.code}")
                    return Outcome(False, "suppressed")
                raise
            except SandboxUnavailable:
                return Outcome(False, "system")
            # Sunucunun uygun gördüğü kampanyalar arasında daha iyisi varsa onu iste.
            eligible = quote.get("eligible_campaigns") or []
            best = max(eligible, key=lambda e: e.get("discount_usd", 0), default=None)
            if best and best.get("discount_usd", 0) > float(quote.get("discount_usd") or 0) and best["code"] not in tried:
                queue.insert(0, best["code"])
                continue
            same_request = previous and previous.get("tier_id") == quote.get("tier_id") and int(
                previous.get("quantity", 1)) == int(quote.get("quantity", 1))
            if same_request and round(float(previous["final_price_usd"]), 2) != round(float(quote["final_price_usd"]), 2):
                ctx.price_changed_from = float(previous["final_price_usd"])  # müşteriye söylenecek
            ctx.quote = quote
            self._trace(ctx, "quote", quote_id=quote["quote_id"], final=quote["final_price_usd"], code=quote.get("campaign_code"))
            return Outcome(True, "quote", quote)
        return Outcome(False, "system")

    # ------------------------------------------------------------------ hold

    async def ensure_hold(self, ctx: LeadContext) -> Outcome:
        for _ in range(3):
            quoted = await self.ensure_quote(ctx)
            if not quoted.ok or quoted.kind != "quote":
                return quoted
            quote = ctx.quote or {}
            if ctx.hold and ctx.hold.get("state") == "active" and ctx.hold.get("quote_id") == quote.get("quote_id"):
                return Outcome(True, "hold", ctx.hold)
            key = keys.hold_key(quote["quote_id"], ctx.hold_gen)
            try:
                hold = await self.effects.run(
                    key, ctx.lead_id, "hold", {"quote_id": quote["quote_id"]},
                    lambda p, key=key: self.client.create_hold(p["quote_id"], key=key),
                )
            except SandboxError as err:
                if err.code == "QUOTE_STALE":
                    self._invalidate_quote(ctx)
                    continue
                if err.code == "TIER_SOLD_OUT":
                    return Outcome(False, "sold_out")
                if err.code == "ELIGIBILITY_NOT_MET":
                    return Outcome(False, "not_eligible")
                if err.is_consent:
                    ctx.suppress("all", f"server_{err.code}")
                    return Outcome(False, "suppressed")
                raise
            except SandboxUnavailable:
                return Outcome(False, "system")
            if hold.get("state") != "active":  # eski bir hold'un kayıtlı yanıtı döndü
                ctx.hold_gen += 1
                continue
            ctx.hold = hold
            self._trace(ctx, "hold", hold_id=hold["hold_id"], expires_at=hold.get("expires_at"))
            return Outcome(True, "hold", hold)
        return Outcome(False, "system")

    def _invalidate_quote(self, ctx: LeadContext) -> None:
        """Eskimiş quote: yenisi alınır. Fiyat değişmişse müşteriye söylenmek üzere eski fiyat saklanır."""
        if ctx.quote:
            ctx.quote = {**ctx.quote, "business_version": "stale"}
        ctx.hold = None
        ctx.hold_gen = 0
        ctx.clear_pending("order_confirm")  # yeni quote için onay yeniden istenir

    async def release_hold(self, ctx: LeadContext) -> None:
        hold = ctx.hold
        if not hold or hold.get("state") != "active":
            return
        try:
            await self.effects.run(
                keys.release_key(hold["hold_id"]), ctx.lead_id, "release", {"hold_id": hold["hold_id"]},
                lambda p: self.client.release_hold(p["hold_id"], key=keys.release_key(p["hold_id"])),
            )
        except (SandboxError, SandboxUnavailable) as err:
            self._trace(ctx, "release_failed", error=str(err))
        ctx.hold = {**hold, "state": "released"}
        ctx.hold_gen += 1

    # ------------------------------------------------------------------ confirm

    async def existing_order(self, ctx: LeadContext) -> dict[str, Any] | None:
        orders = _active(await self.client.orders(lead_id=ctx.lead_id))
        if len(orders) > 1:
            self._trace(ctx, "DUPLICATE_ORDERS", order_ids=[o["order_id"] for o in orders])
        return orders[0] if orders else None

    async def confirm(self, ctx: LeadContext) -> Outcome:
        """Yalnızca müşterinin açık onayından sonra çağrılır."""
        try:
            existing = await self.existing_order(ctx)
        except SandboxUnavailable:
            return Outcome(False, "system")
        if existing:
            ctx.order = existing
            return Outcome(True, "order", existing)
        for _ in range(3):
            quote, hold = ctx.quote, ctx.hold
            if not quote or not hold:
                return Outcome(False, "reconfirm")
            key = keys.confirm_key(quote["quote_id"], hold["hold_id"])
            body = {"quote_id": quote["quote_id"], "hold_id": hold["hold_id"], "approval_id": ctx.approval_id}
            try:
                order = await self.effects.run(
                    key, ctx.lead_id, "confirm", body,
                    lambda p, key=key: self.client.confirm_order(p["quote_id"], p["hold_id"], key=key,
                                                                 approval_id=p["approval_id"]),
                )
            except SandboxError as err:
                if err.code == "HOLD_EXPIRED":
                    ctx.hold, ctx.hold_gen = None, ctx.hold_gen + 1
                    held = await self.ensure_hold(ctx)
                    if not held.ok:
                        return held
                    if (ctx.quote or {}).get("quote_id") != quote["quote_id"]:
                        return Outcome(False, "reconfirm")  # yeni quote: onay yeniden gerekir
                    continue
                if err.code == "QUOTE_STALE":
                    self._invalidate_quote(ctx)
                    held = await self.ensure_hold(ctx)
                    return held if not held.ok else Outcome(False, "reconfirm")
                if err.code == "GUEST_CONFIRMATION_MISSING":
                    return Outcome(False, "confirm_missing")
                if err.code == "ELIGIBILITY_NOT_MET":
                    return Outcome(False, "not_eligible")
                if err.is_consent:
                    ctx.suppress("all", f"server_{err.code}")
                    return Outcome(False, "suppressed")
                raise
            except SandboxUnavailable:
                # Yanıt alınamadı: sipariş oluşmuş olabilir. Okuyarak mutabakat yapılır.
                try:
                    found = await self.existing_order(ctx)
                except SandboxUnavailable:
                    found = None
                if found:
                    ctx.order = found
                    return Outcome(True, "order", found)
                return Outcome(False, "system")
            expected = round(float(quote["final_price_usd"]), 2)
            if round(float(order.get("amount_usd", expected)), 2) != expected:
                self._trace(ctx, "AMOUNT_MISMATCH", order=order.get("amount_usd"), quote=expected)
            ctx.order = order
            ctx.hold = {**hold, "state": "consumed"}
            ctx.clear_pending()
            ctx.price_changed_from = None
            self._trace(ctx, "order", order_id=order["order_id"], state=order.get("state"), amount=order.get("amount_usd"))
            try:
                await self.existing_order(ctx)  # tek sipariş doğrulaması (çift varsa iz kaydına düşer)
            except SandboxUnavailable:
                pass
            return Outcome(True, "order", order)
        return Outcome(False, "system")

    # ------------------------------------------------------------------ onaylı talepler

    async def request_eligibility(self, ctx: LeadContext, note: str | None = None) -> Outcome:
        if ctx.eligibility:
            return Outcome(True, "eligibility", ctx.eligibility)
        key = keys.eligibility_key(self._run_key(), ctx.lead_id, ctx.tier_id or "")
        try:
            req = await self.effects.run(
                key, ctx.lead_id, "eligibility", {"tier_id": ctx.tier_id, "note": note},
                lambda p: self.client.create_eligibility_request(ctx.lead_id, p["tier_id"], key=key, note=p["note"]),
            )
        except (SandboxError, SandboxUnavailable) as err:
            self._trace(ctx, "eligibility_failed", error=str(err))
            return Outcome(False, "system")
        ctx.eligibility = req
        return Outcome(True, "eligibility", req)

    async def request_matchmaking(self, ctx: LeadContext, slot_id: str, note: str | None = None) -> Outcome:
        key = keys.matchmaking_key(self._run_key(), ctx.lead_id, slot_id)
        try:
            req = await self.effects.run(
                key, ctx.lead_id, "matchmaking", {"slot_id": slot_id, "note": note},
                lambda p: self.client.create_matchmaking_request(ctx.lead_id, p["slot_id"], key=key, note=p["note"]),
            )
        except (SandboxError, SandboxUnavailable) as err:
            self._trace(ctx, "matchmaking_failed", error=str(err))
            return Outcome(False, "system")
        if not any(m.get("request_id") == req.get("request_id") for m in ctx.matchmaking):
            ctx.matchmaking.append(req)
        return Outcome(True, "matchmaking", req)
