"""Bağlam kaydı: bir lead hakkında bildiğimiz her şey (plan/EK-B, B2).

Üç kanal aynı kaydı kullanır. Dolu bilgi yeniden sorulmaz. Her bilginin kaynağı tutulur;
çıkarımla alan doldurulmaz.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

from ..sandbox import normalize
from ..textutil import fold

CHANNELS = ("voice", "whatsapp", "email")
SEGMENT_LABEL = {
    "tr": {"founder": "kurucu", "investor": "yatırımcı", "operator": "profesyonel", "student": "öğrenci",
           "technology_professional": "teknoloji profesyoneli", "ecosystem_builder": "ekosistem temsilcisi"},
    "en": {"founder": "founder", "investor": "investor", "operator": "professional", "student": "student",
           "technology_professional": "technology professional", "ecosystem_builder": "ecosystem builder"},
}
OBJECTION_TYPES = frozenset({"investor_guarantee", "travel_cost", "online_value", "price", "eligibility", "schedule",
                             "think", "consult"})


def objection_type_from_text(text: str) -> str:
    t = fold(text)
    if any(k in t for k in ("garanti", "guarantee", "investor matching")):
        return "investor_guarantee"
    if any(k in t for k in ("ucus", "ucak", "masraf", "flight", "travel", "otel")):
        return "travel_cost"
    if "online" in t:
        return "online_value"
    if any(k in t for k in ("fiyat", "pahali", "price", "expensive")):
        return "price"
    if any(k in t for k in ("uygunluk", "eligib")):
        return "eligibility"
    if any(k in t for k in ("takvim", "tarih", "schedule")):
        return "schedule"
    return "other"


@dataclass
class LeadContext:
    lead_id: str
    name: str = ""
    city: str = ""
    country: str = ""
    country_code: str = ""
    market: str = "OTHER"
    source: str = ""
    segment: str | None = None
    segment_source: str | None = None
    crm_segment: str | None = None  # kayıttaki segment; müşterinin beyanı sunucuda karşılık bulmazsa buna dönülür
    open_question: str | None = None  # kayıtlardan yanıtlanamayan son soru; müşteri "iletin" derse ekibe gider
    no_more_offers: bool = False  # müşteri yer ayırma teklifini reddetti: kendisi istemedikçe yeniden sorulmaz
    no_followup: bool = False  # müşteri yazılı takip istemediğini söyledi: özet ve bilgilendirme gönderilmez
    cancel_requested: bool = False  # müşteri siparişin iptalini istedi; ekibe iletildi
    blocked_tiers: list[str] = field(default_factory=list)  # sunucunun uygunluk nedeniyle reddettiği biletler
    goal: str | None = None
    goal_source: str | None = None
    budget_usd: float | None = None
    budget_source: str | None = None
    quantity: int = 1
    language: str = "tr"
    objections: list[dict[str, Any]] = field(default_factory=list)
    crm_stage: str = "new"
    crm_version: str | None = None
    crm_language: str | None = None  # CRM'deki dil etiketi, yazarken biçimi korumak için ("tr-TR")
    crm_objection: str | None = None  # CRM'deki itiraz metni
    crm_rejected: list[str] = field(default_factory=list)  # sunucunun yazmayı reddettiği alanlar; yeniden gönderilmez
    student_verified: bool = False
    permissions: dict[str, Any] = field(default_factory=dict)
    permissions_unknown: bool = False  # son okumada izin bilgisi alınamadı (geçici); opt-out anlamına gelmez
    suppressed: dict[str, str] = field(default_factory=dict)
    not_interested: bool = False
    handoff: dict[str, Any] | None = None
    # ticaret
    tier_id: str | None = None
    quote: dict[str, Any] | None = None
    quote_gen: int = 0
    hold: dict[str, Any] | None = None
    hold_gen: int = 0
    probed: bool = False
    budget_noted: bool = False
    order: dict[str, Any] | None = None
    approval_id: str | None = None
    approved_quote: str | None = None  # sunucunun müşteri onayını kaydettiği quote (customer.approval_recorded)
    eligibility: dict[str, Any] | None = None
    matchmaking: list[dict[str, Any]] = field(default_factory=list)
    price_changed_from: float | None = None
    # konuşma
    # Kanal başına bekleyen soru: {"whatsapp": {"type": "order_confirm", "quote_id": ...}}
    pending_question: dict[str, dict[str, Any]] = field(default_factory=dict)
    promises: list[dict[str, Any]] = field(default_factory=list)
    touches: dict[str, int] = field(default_factory=dict)
    replies: dict[str, int] = field(default_factory=dict)  # kanal başına, ilerleme olmadan verilen yazılı yanıt sayısı
    threads: dict[str, str] = field(default_factory=dict)
    email_subject: str | None = None  # e-posta yazışmasının konusu ("Re:" öneki olmadan)
    last_inbound: dict[str, str] = field(default_factory=dict)
    last_outbound: dict[str, str] = field(default_factory=dict)
    greeted: dict[str, bool] = field(default_factory=dict)
    engaged: bool = False
    recommended: bool = False
    price_presented: bool = False
    hold_offered: bool = False
    refusals: int = 0
    confirm_attempts: int = 0
    sim_count: int = 0
    active_sim: dict[str, Any] | None = None
    outreach_started: bool = False
    callback_note: str | None = None
    preferred_channel: str | None = None
    transcript: list[dict[str, str]] = field(default_factory=list)
    crm_digest: str | None = None

    # ------------------------------------------------------------------ kurulum

    @classmethod
    def from_lead(cls, lead: dict[str, Any]) -> "LeadContext":
        ctx = cls(lead_id=normalize.lead(lead)["lead_id"])
        ctx.refresh_from_lead(lead, None)
        return ctx

    def refresh_from_lead(self, lead: dict[str, Any], etag: str | None) -> None:
        """Sunucudaki lead kaydını işler. Olgularda sunucu kazanır; müşterinin beyanı korunur."""
        lead = normalize.lead(lead)  # iki alan adlandırmasını da kabul eder; tekrarı zararsızdır
        self.name = lead.get("name") or self.name
        self.city = lead.get("city") or self.city
        self.country = lead.get("country") or self.country
        self.country_code = lead.get("country_code") or self.country_code
        self.market = lead.get("market") or self.market
        self.source = lead.get("source") or self.source
        self.crm_stage = lead.get("deal_stage") or self.crm_stage
        self.crm_version = etag or str(lead.get("version", self.crm_version or ""))
        self.crm_language = lead.get("preferred_language") or None
        self.crm_objection = lead.get("key_objection") or None
        self.student_verified = bool(lead.get("student_verified"))
        self.permissions_unknown = bool(lead.get("permissions_unknown"))
        if self.permissions_unknown:
            # İzin şu an okunamadı: eski izinlere güvenilmez (müşteri arada opt-out etmiş olabilir). Bu bir
            # opt-out DEĞİLDİR: kanal bastırılmaz, yalnızca bu okumada temas edilmez.
            self.permissions = {}
        else:
            self.permissions = dict(lead.get("permissions") or self.permissions)
        if self.permissions.get("opted_out_all"):
            self.suppressed.setdefault("all", "server_opt_out")
        self.crm_segment = lead.get("segment") or self.crm_segment
        if self.segment_source != "customer" and lead.get("segment"):
            self.segment, self.segment_source = lead["segment"], "crm"
        if self.budget_source != "customer" and lead.get("budget_usd") is not None:
            self.budget_usd, self.budget_source = float(lead["budget_usd"]), "crm"
        details = lead.get("details") or {}
        if self.goal is None and details.get("goal"):
            self.goal, self.goal_source = str(details["goal"]), "crm"
        for text in details.get("objections") or []:
            self._known_objection(objection_type_from_text(str(text)), str(text))
        kind = lead.get("key_objection_type")
        if kind and not self.objections:
            # Bilinen türlerden biri değilse serbest metindir: anahtar kelimeyle sınıflanır, metin saklanır.
            known = str(kind) in OBJECTION_TYPES
            self._known_objection(str(kind) if known else objection_type_from_text(str(kind)), "" if known else str(kind))
        if lead.get("language") and not self.transcript:
            self.language = lead["language"]
        if self.crm_stage == "not_interested":
            self.not_interested = True

    def _known_objection(self, kind: str, text: str) -> None:
        if not any(o["type"] == kind for o in self.objections):
            self.objections.append({"type": kind, "text": text, "status": "known"})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LeadContext":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    # ------------------------------------------------------------------ sorgular

    @property
    def first_name(self) -> str:
        return self.name.split(" ")[0] if self.name else ""

    def is_suppressed(self, channel: str) -> bool:
        return "all" in self.suppressed or channel in self.suppressed

    def channel_open(self, channel: str) -> bool:
        """Sunucu izni VE yerel bastırma birlikte: hangisi daha kısıtlayıcıysa o."""
        if self.is_suppressed(channel) or self.permissions.get("opted_out_all"):
            return False
        return bool(self.permissions.get(channel))

    def open_channels(self) -> list[str]:
        return [c for c in CHANNELS if self.channel_open(c)]

    @property
    def selling(self) -> bool:
        return not (self.not_interested or self.order or self.handoff or "all" in self.suppressed)

    def open_objections(self) -> list[dict[str, Any]]:
        return [o for o in self.objections if o["status"] == "open"]

    # ------------------------------------------------------------------ değişiklikler

    def pending(self, channel: str) -> dict[str, Any] | None:
        return self.pending_question.get(channel)

    def set_pending(self, channel: str, question: dict[str, Any] | None) -> None:
        if question is None:
            self.pending_question.pop(channel, None)
        else:
            self.pending_question[channel] = question

    def clear_pending(self, kind: str | None = None) -> None:
        """Bekleyen soruları siler; ``kind`` verilirse yalnızca o türdekileri."""
        for channel in list(self.pending_question):
            if kind is None or self.pending_question[channel].get("type") == kind:
                del self.pending_question[channel]

    def suppress(self, scope: str, reason: str) -> None:
        self.suppressed[scope] = reason
        if scope == "all":
            self.clear_pending()
        else:
            self.set_pending(scope, None)

    def raise_objection(self, kind: str, text: str) -> None:
        for o in self.objections:
            if o["type"] == kind:
                o["status"], o["text"] = "open", text or o["text"]
                return
        self.objections.append({"type": kind, "text": text, "status": "open"})

    def address_objection(self, kind: str) -> None:
        for o in self.objections:
            if o["type"] == kind:
                o["status"] = "addressed"

    def add_turn(self, channel: str, speaker: str, text: str) -> None:
        self.transcript.append({"channel": channel, "speaker": speaker, "text": text})
        if len(self.transcript) > 80:
            del self.transcript[: len(self.transcript) - 80]

    def last_customer_text(self) -> str:
        return next((t["text"] for t in reversed(self.transcript) if t["speaker"] == "customer"), "")

    def channels_used(self) -> list[str]:
        seen: list[str] = []
        for turn in self.transcript:
            if turn["speaker"] == "agent" and turn["channel"] not in seen:
                seen.append(turn["channel"])
        return seen

    # ------------------------------------------------------------------ özet

    def capsule(self, tier_name: str = "") -> str:
        """Kanallar arası bağlam özeti; lead'in ``notes`` alanına da yazılır."""
        lines = []
        if self.segment:
            lines.append(f"rol: {SEGMENT_LABEL['tr'].get(self.segment, self.segment)} [{self.segment_source}]")
        if self.goal:
            lines.append(f"hedef: {self.goal} [{self.goal_source}]")
        if self.budget_usd is not None:
            lines.append(f"bütçe: {self.budget_usd:g} USD [{self.budget_source}]")
        if self.quantity != 1:
            lines.append(f"adet: {self.quantity}")
        shown = [o for o in self.objections if o["status"] != "known"]
        if shown:
            lines.append("itirazlar: " + ", ".join(f"{o['type']} ({o['status']})" for o in shown))
        if self.quote:
            code = self.quote.get("campaign_code")
            lines.append(
                f"öneri: {tier_name or self.tier_id}; quote {self.quote.get('final_price_usd')} USD"
                + (f", {code}" if code else "")
            )
        if self.order:
            lines.append(f"sipariş: {self.order.get('order_id')} ({self.order.get('state')})")
        lines.append(f"dil: {self.language}")
        used = self.channels_used()
        if used:
            lines.append("kanallar: " + ", ".join(used))
        if self.promises:
            lines.append("verilen sözler: " + "; ".join(
                f"{p['what']} ({'yapıldı' if p.get('done') else 'bekliyor'})" for p in self.promises))
        if self.suppressed:
            lines.append("bastırma: " + ", ".join(f"{k} ({v})" for k, v in self.suppressed.items()))
        if self.handoff:
            lines.append(f"insan devri: {self.handoff.get('reason')}")
        return "\n".join(lines)
