"""Hamleler ve hamle maskesi (plan/EK-B, B5).

Her turda kod, o anki durumda geçerli hamleleri hesaplar. Konuşma katmanı (kural tabanlı
ya da LLM) yalnızca bu kümeden seçebilir. Garanti vermek, onaysız sipariş açmak veya
bastırılmış bir kanala yazmak kümede hiç yer almaz.
"""

from __future__ import annotations

from .context import LeadContext

GREET = "greet"
PROBE = "probe"
RECOMMEND = "recommend"
PRICE = "price"
ANSWER = "answer"
NOT_IN_RECORDS = "not_in_records"
OBJECTION = "objection"
NO_GUARANTEE = "no_guarantee"
ELIGIBILITY = "eligibility"
MATCHMAKING = "matchmaking"
OFFER_HOLD = "offer_hold"
ASK_CONFIRM = "ask_confirm"
ORDER_RESULT = "order_result"
PROBLEM = "problem"
CHANNEL_SWITCH = "channel_switch"
CALLBACK = "callback"
HANDOFF = "handoff"
CLOSE = "close"
CLARIFY = "clarify"
ACK = "ack"
BUDGET = "budget"

# Satış hamleleri: sipariş, ret veya devirden sonra kullanılamaz. Eşleştirme başvurusu satış hamlesi
# değildir; bilet alındıktan sonra da açılabilir.
SALES_MOVES = frozenset({PROBE, RECOMMEND, PRICE, OFFER_HOLD, ASK_CONFIRM, ELIGIBILITY, BUDGET})
ALWAYS = frozenset({ANSWER, NOT_IN_RECORDS, NO_GUARANTEE, OBJECTION, PROBLEM, CHANNEL_SWITCH, CALLBACK,
                    HANDOFF, CLOSE, CLARIFY, ACK})


def legal_moves(ctx: LeadContext, channel: str) -> frozenset[str]:
    """O anki durumda ``channel`` üzerinde yapılabilecek hamleler."""
    if ctx.is_suppressed(channel):
        return frozenset()
    moves = set(ALWAYS)
    if not ctx.greeted.get(channel):
        moves.add(GREET)
    if ctx.order:
        moves.add(ORDER_RESULT)
    if ctx.tier_id and not ctx.not_interested:
        moves.add(MATCHMAKING)  # satıştan sonra da başvuru açılabilir
    if ctx.selling:
        if not ctx.goal:
            moves.add(PROBE)
        if ctx.segment and ctx.tier_id:
            moves.add(RECOMMEND)
            moves.add(ELIGIBILITY)
        if ctx.quote:
            moves.add(PRICE)
            moves.add(OFFER_HOLD)
            moves.add(BUDGET)
        if ctx.quote and ctx.hold and ctx.hold.get("state") == "active":
            moves.add(ASK_CONFIRM)
    return frozenset(moves)


def filter_legal(parts: list[tuple[str, dict]], ctx: LeadContext, channel: str) -> list[tuple[str, dict]]:
    """Geçersiz hamleleri plandan çıkarır (savunma katmanı; plan zaten kurallara uymalıdır)."""
    allowed = legal_moves(ctx, channel)
    return [part for part in parts if part[0] in allowed]
