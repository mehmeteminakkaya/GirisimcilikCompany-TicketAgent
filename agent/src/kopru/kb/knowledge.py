"""Bilgi bankası: sunucudan çekilen etkinlik verisi (plan/EK-B, B10).

Ajanın söylediği her olgu buradaki bir kayda dayanır. Fiyat için tek kaynak quote'tur;
buradaki kampanya hesabı yalnızca hangi kodun isteneceğini seçmek içindir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from ..textutil import fold


def _zone(name: str) -> tzinfo:
    """Etkinliğin saat dilimi. Saat dilimi veritabanı yoksa (Windows) İstanbul için sabit UTC+3 kullanılır."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:
        return timezone(timedelta(hours=3)) if name == "Europe/Istanbul" else timezone.utc


def local_day(value: str, zone: tzinfo) -> str:
    """ISO tarih veya tarih-saat metnini etkinliğin saat dilimindeki güne çevirir ("2027-02-28")."""
    if not value or len(value) <= 10:
        return value or ""
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value[:10]
    return moment.astimezone(zone).date().isoformat() if moment.tzinfo else value[:10]

_MONTHS = {
    "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}

# Konu -> SSS sorusunda aranacak (katlanmış) anahtar kelimeler.
_FAQ_TOPICS: dict[str, tuple[str, ...]] = {
    "guarantee": ("garanti mi", "gorusme sozu"),
    "travel": ("seyahat", "otel"),
    "refund": ("iade",),
    "speakers": ("konusmaci",),
    "venue": ("nerede",),
    "combine": ("birlestir",),
    "investor_pass": ("investor pass",),
    "student": ("ogrenci",),
    "matchmaking": ("matchmaking erisimi",),
    "language": ("ingilizce",),
}


@dataclass
class KnowledgeBase:
    event: dict[str, Any] = field(default_factory=dict)
    tiers: dict[str, dict[str, Any]] = field(default_factory=dict)
    campaigns: list[dict[str, Any]] = field(default_factory=list)
    agenda: list[dict[str, Any]] = field(default_factory=list)
    slots: list[dict[str, Any]] = field(default_factory=list)
    faq: list[dict[str, Any]] = field(default_factory=list)
    policies: dict[str, Any] = field(default_factory=dict)
    business_version: str | None = None

    @classmethod
    async def load(cls, client: Any) -> "KnowledgeBase":
        kb = cls(
            event=await client.event_info(),
            tiers={t["tier_id"]: t for t in await client.tickets()},
            campaigns=await client.campaigns(),
            agenda=await client.agenda(),
            slots=await client.meeting_slots(),
            faq=await client.faq(),
            policies=await client.policies(),
        )
        kb.business_version = client.business_version
        return kb

    async def refresh_live(self, client: Any) -> None:
        """Stok ve slot gibi anlık değişen verileri tazeler."""
        self.tiers = {t["tier_id"]: t for t in await client.tickets()}
        self.slots = await client.meeting_slots()
        self.business_version = client.business_version

    # ------------------------------------------------------------------ biletler

    def tier(self, tier_id: str | None) -> dict[str, Any] | None:
        return self.tiers.get(tier_id or "")

    def tier_name(self, tier_id: str | None) -> str:
        tier = self.tier(tier_id)
        return tier["name"] if tier else (tier_id or "")

    def list_price(self, tier_id: str | None) -> float | None:
        tier = self.tier(tier_id)
        return float(tier["price_usd"]) if tier else None

    def available(self, tier_id: str | None) -> int | None:
        tier = self.tier(tier_id)
        return (tier or {}).get("availability", {}).get("available")

    def requires_approval(self, tier_id: str | None) -> bool:
        return bool((self.tier(tier_id) or {}).get("requires_approval"))

    # ------------------------------------------------------------------ kampanyalar

    def campaign(self, code: str | None) -> dict[str, Any] | None:
        return next((c for c in self.campaigns if c["code"] == code), None)

    def candidate_campaigns(self, country_code: str, tier_id: str, today: str) -> list[dict[str, Any]]:
        """Kurallara göre uygun görünen kampanyalar, tahmini indirime göre azalan sırada.

        Yalnızca hangi kodun isteneceğini seçer; geçerliliğe ve fiyata sunucu karar verir.
        """
        price = self.list_price(tier_id) or 0.0
        found: list[tuple[float, dict[str, Any]]] = []
        for c in self.campaigns:
            if not c.get("active", True) or tier_id not in c.get("eligible_tiers", []):
                continue
            countries = c.get("countries") or []
            if countries and country_code not in countries:
                continue
            starts, ends = self.day(c.get("starts", "")), self.day(c.get("ends", ""))
            if today and ((starts and today < starts) or (ends and today > ends)):
                continue
            value = float(c.get("value") or 0)
            estimate = price * value / 100 if c.get("kind") == "percent" else value
            found.append((estimate, c))
        return [c for _, c in sorted(found, key=lambda pair: -pair[0])]

    # ------------------------------------------------------------------ SSS, program, slot

    def faq_for(self, topic: str) -> dict[str, Any] | None:
        keywords = _FAQ_TOPICS.get(topic, ())
        for entry in self.faq:
            question = fold(entry.get("question", ""))
            if any(k in question for k in keywords):
                return entry
        return None

    def sessions_for(self, tier_id: str | None, limit: int = 3) -> list[dict[str, Any]]:
        """Biletin girebildiği oturumlar; bilete özgü olanlar önce gelir."""
        mine = [s for s in self.agenda if tier_id in s.get("access", [])]
        mine.sort(key=lambda s: (len(s.get("access", [])), s.get("date", ""), s.get("start", "")))
        return mine[:limit]

    def open_slots(self, slot_type: str | None = None) -> list[dict[str, Any]]:
        return [s for s in self.slots if s.get("available", 0) > 0 and (slot_type is None or s.get("kind") == slot_type)]

    def slot_text(self, slot: dict[str, Any], lang: str) -> str:
        """Slotun okunur zamanı: "15 Mayıs 15:00" veya "15 May at 15:00"."""
        date = slot.get("date", "")
        if len(date) < 10:
            return slot.get("time", "")
        month = _MONTHS["en" if lang == "en" else "tr"][int(date[5:7]) - 1]
        joiner = " at " if lang == "en" else " "
        return f"{int(date[8:10])} {month}{joiner}{slot.get('time', '')}"

    # ------------------------------------------------------------------ etkinlik

    def day(self, value: str) -> str:
        """Bir tarih veya tarih-saat metninin etkinlik saat dilimindeki günü."""
        return local_day(value, _zone(self.event.get("timezone", "Europe/Istanbul")))

    def dates_text(self, lang: str) -> str:
        start, end = self.event.get("start_date", ""), self.event.get("end_date", "")
        if len(start) < 10 or len(end) < 10:
            return ""
        month = _MONTHS["en" if lang == "en" else "tr"][int(start[5:7]) - 1]
        return f"{int(start[8:10])}–{int(end[8:10])} {month} {start[:4]}"

    def campaign_until_text(self, code: str | None, lang: str) -> str:
        c = self.campaign(code)
        until = self.day((c or {}).get("ends", ""))
        if len(until) < 10:
            return ""
        month = _MONTHS["en" if lang == "en" else "tr"][int(until[5:7]) - 1]
        return f"{int(until[8:10])} {month} {until[:4]}"

    @property
    def event_name(self) -> str:
        return self.event.get("name", "Girişimciler Global Connect 2027")

    @property
    def hold_minutes(self) -> int:
        return int(self.policies.get("ticket_hold_minutes", 15))
