"""Karar motoru: saf fonksiyonlar, LLM içermez (plan/EK-B, B3–B4).

"Bütçe veya segment değişince öneri tutarlı ve kurallara uygun değişir" beklentisi
bu dosyadaki fonksiyonların birim testleriyle doğrulanır.
"""

from __future__ import annotations

from typing import Any

from ..config import Settings
from .context import LeadContext

SEGMENT_TIER = {
    "founder": "pass_founder",
    "investor": "pass_investor",
    "operator": "pass_community",
    "student": "pass_student",
    # Sitenin arayüz etiketlerinde geçen ek segmentler: girişimcilik ekosistemine ilgi duyan profesyoneller.
    "technology_professional": "pass_community",
    "ecosystem_builder": "pass_community",
}
# Bütçe yetmezse sunulabilecek, herkese açık daha ucuz bilet.
FALLBACK_TIER = {"founder": "pass_community", "investor": "pass_community"}

STAGE_RANK = {"new": 0, "contacted": 1, "interested": 2, "qualified": 3, "proposal_sent": 4, "booked": 6}
CHANNEL_ORDER = ("voice", "whatsapp", "email")
SKIP_STAGES = ("booked", "not_interested")


def recommend_tier(segment: str | None) -> str | None:
    """Segmentten bilet. Yaş veya profil çıkarımı yapılmaz; segment CRM'den veya müşteriden gelir."""
    return SEGMENT_TIER.get(segment or "")


def fallback_tier(segment: str | None) -> str | None:
    return FALLBACK_TIER.get(segment or "")


def budget_fits(budget_usd: float | None, price_usd: float | None) -> bool | None:
    """Bütçe fiyatı karşılıyor mu? Biri bilinmiyorsa None."""
    if budget_usd is None or price_usd is None:
        return None
    return float(budget_usd) >= float(price_usd)


def first_channel(ctx: LeadContext) -> str | None:
    """İlk temas kanalı: müşteri tercihi, yoksa ses, WhatsApp, e-posta sırası; yalnızca izinli kanallar."""
    if ctx.preferred_channel and ctx.channel_open(ctx.preferred_channel):
        return ctx.preferred_channel
    for channel in CHANNEL_ORDER:
        if ctx.channel_open(channel):
            return channel
    return None


def written_channel(ctx: LeadContext, prefer: str = "whatsapp") -> str | None:
    """Yazılı takip için kanal: tercih edilen izinliyse o, değilse diğeri."""
    for channel in (prefer, "email" if prefer == "whatsapp" else "whatsapp"):
        if ctx.channel_open(channel):
            return channel
    return None


def skip_outreach_reason(lead: dict[str, Any]) -> str | None:
    """Otomatik modda bu lead'e neden temas başlatılmayacağını döndürür; başlatılabilirse None."""
    perms = lead.get("permissions", {})
    if perms.get("opted_out_all"):
        return "opt_out"
    if lead.get("deal_stage") in SKIP_STAGES:
        return f"stage_{lead['deal_stage']}"
    if not any(perms.get(c) for c in CHANNEL_ORDER):
        return "no_consent"
    return None


def outreach_priority(lead: dict[str, Any]) -> tuple[int, int]:
    """Küçük değer önce gelir: teklif aşamasına yakın olan ve niyet skoru yüksek olan önce."""
    return (-STAGE_RANK.get(lead.get("deal_stage", "new"), 0), -int(lead.get("intent_score") or 0))


def can_touch(ctx: LeadContext, channel: str, settings: Settings) -> bool:
    """Dokunuş sınırı. ``ctx.touches`` gönderilmek üzere olan mesajı da sayar.

    Kanal başına: ilk mesaj ve en fazla ``max_unanswered_per_channel`` yanıtsız takip.
    Toplamda: ``max_unanswered_total`` yanıtsız dokunuş. Müşteri yanıt verince sayaç sıfırlanır.
    """
    if ctx.touches.get(channel, 0) > settings.max_unanswered_per_channel + 1:
        return False
    return sum(ctx.touches.values()) <= settings.max_unanswered_total


def target_crm_stage(ctx: LeadContext) -> str | None:
    """Konuşmanın geldiği yere göre CRM aşaması. Emin değilsek ilerletmeyiz."""
    if ctx.not_interested or "all" in ctx.suppressed:
        return "not_interested"
    if ctx.price_presented:
        return "proposal_sent"
    if ctx.recommended and ctx.segment and ctx.goal and ctx.engaged:
        return "qualified"
    if ctx.engaged:
        return "interested"
    if ctx.outreach_started:
        return "contacted"
    return None


def stage_moves_forward(current: str, target: str | None) -> bool:
    """``booked`` yalnızca sunucu tarafından atanır; aşama yalnızca ileri gider."""
    if target is None or target == current or current == "booked" or target == "booked":
        return False
    if target == "not_interested":
        return current != "not_interested"
    if current == "not_interested":
        return False
    return STAGE_RANK.get(target, 0) > STAGE_RANK.get(current, 0)


def next_action_text(ctx: LeadContext) -> str:
    if ctx.handoff:
        return f"insan devri: {ctx.handoff.get('reason', '')}".strip()
    if "all" in ctx.suppressed:
        return "temas yok: tüm kanallarda opt-out"
    if ctx.not_interested:
        return "temas yok: müşteri ilgilenmediğini söyledi"
    if ctx.order:
        state = ctx.order.get("state")
        return "sipariş onay bekliyor; sonucu bildir" if state == "pending_approval" else "satış tamamlandı; soru gelirse yanıtla"
    if ctx.callback_note:
        return f"geri arama: {ctx.callback_note}"
    if ctx.suppressed:
        closed = ", ".join(sorted(ctx.suppressed))
        return f"yeni temas başlatılmaz ({closed} kanalında opt-out); müşteri yazarsa yanıtla"
    if any(q.get("type") == "order_confirm" for q in ctx.pending_question.values()):
        return "onay sorusuna yanıt bekleniyor"
    if ctx.eligibility and ctx.eligibility.get("state") == "requested":
        return "uygunluk sonucu bekleniyor"
    if ctx.price_presented:
        return "teklife yanıt bekleniyor"
    if ctx.outreach_started:
        return "müşteri yanıtı bekleniyor"
    return "ilk temas"
