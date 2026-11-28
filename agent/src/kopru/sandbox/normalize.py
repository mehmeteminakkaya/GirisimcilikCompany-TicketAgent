"""Sunucu yanıtlarını ajanın kullandığı tek biçime çevirir.

API dokümanındaki örnekler (``lead_id``, ``tier_id``) ile sitenin canlı veri kümesindeki alan
adları (``id``, ``location.country``, ``q``/``a``, ``discount_type``) birbirinden farklı.
Gerçek yanıtların hangisini kullandığı keşifte kesinleşecek; o zamana kadar ajan ikisini de
kabul eder. Bilinmeyen alanlar olduğu gibi korunur; ajanın geri kalanı yalnızca buradaki
"kanonik" alan adlarını okur.
"""

from __future__ import annotations

from typing import Any

# Ajanın itiraz türü -> CRM'deki okunur metin. İlk dördü canlı kayıtlarda geçen metinlerdir;
# diğerleri ajan yazarken aynı üslupta kullanılır.
_OBJECTION_LABELS = {
    "online_value": "Value versus online networking",
    "investor_guarantee": "Investor matching expectations",
    "eligibility": "Ticket eligibility",
    "travel_cost": "Travel justification",
    "price": "Ticket price",
    "schedule": "Schedule conflict",
    "think": "Needs time to decide",
    "consult": "Needs to consult a partner",
}
# CRM'deki itiraz metni -> ajanın itiraz türü. Eşleşmeyen metin olduğu gibi kalır.
_OBJECTIONS = {label.lower(): kind for kind, label in _OBJECTION_LABELS.items()}
# Sitenin arayüz etiketlerinde geçen itiraz anahtarları (kayıtlarda bu biçimde de görülebilir).
_OBJECTIONS.update({
    "international_travel_cost": "travel_cost",
    "investor_access_not_guaranteed": "investor_guarantee",
    "ticket_price": "price",
    "discount_eligibility": "price",
    "schedule_conflict": "schedule",
    "networking_relevance": "online_value",
})
_LANGUAGE_TAGS = {"tr": "tr-TR", "en": "en-US"}


def objection_label(kind: str) -> str:
    """Ajanın itiraz türünü CRM'de okunur bir metne çevirir."""
    return _OBJECTION_LABELS.get(kind, kind.replace("_", " ").capitalize())


def language_tag(lang: str, previous: Any = None) -> str:
    """CRM'e yazılacak dil etiketi. Kayıt zaten aynı dildeyse biçimi korunur ("tr" ya da "tr-TR")."""
    if isinstance(previous, str) and previous[:2].lower() == lang:
        return previous
    return _LANGUAGE_TAGS.get(lang, lang)


def _first(raw: dict[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if raw.get(name) is not None:
            return raw[name]
    return default


def _dict(value: Any) -> dict[str, Any]:
    """Sözlük değilse boş sözlük. Canlı veride boş ``details`` alanı metin olarak görülebiliyor."""
    return value if isinstance(value, dict) else {}


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def lead(raw: dict[str, Any]) -> dict[str, Any]:
    location = _dict(raw.get("location"))
    details = _dict(raw.get("details"))
    if details.get("primary_goal") and not details.get("goal"):
        details = {**details, "goal": details["primary_goal"]}
    objection = raw.get("key_objection")
    country_code = str(_first(raw, "country_code", default=location.get("country", "")) or "")
    language = str(raw.get("preferred_language") or "")[:2].lower()
    return {
        **raw,
        "lead_id": _first(raw, "lead_id", "id"),
        "city": _first(raw, "city", default=location.get("city", "")),
        "country_code": country_code,
        "country": _first(raw, "country", default=country_code),
        "time_zone": _first(raw, "time_zone", default=location.get("time_zone")),
        "market": _first(raw, "market", "lead_market", default="OTHER"),
        "interested_tier_id": _first(raw, "interested_tier_id", "interested_tier"),
        "permissions": dict(_dict(raw.get("permissions"))),
        "details": details,
        "key_objection_type": _OBJECTIONS.get(str(objection).strip().lower(), objection) if objection else None,
        "language": language if language in ("tr", "en") else None,
        "student_verified": bool(raw.get("student_verified", False)),
    }


def _stock_state(left: int, capacity: int) -> str:
    """Sitedeki stok etiketleri: tükendi, son yerler (10 ve altı), sınırlı (yüzde 20 ve altı), açık."""
    if left <= 0:
        return "sold_out"
    if left <= 10:
        return "last_seats"
    if capacity and left <= capacity * 0.2:
        return "limited"
    return "open"


def tier(raw: dict[str, Any]) -> dict[str, Any]:
    availability = raw.get("availability")
    if not isinstance(availability, dict) and raw.get("capacity") is not None:
        capacity, confirmed, held = _int(raw["capacity"]), _int(raw.get("confirmed")), _int(raw.get("held"))
        left = max(0, capacity - confirmed - held)
        availability = {"capacity": capacity, "confirmed": confirmed, "held": held, "available": left,
                        "state": _stock_state(left, capacity)}
    return {**raw, "tier_id": _first(raw, "tier_id", "id"), "availability": _dict(availability)}


def campaign(raw: dict[str, Any]) -> dict[str, Any]:
    kind = str(_first(raw, "type", "discount_type", default="")).lower()
    countries = raw.get("eligible_residence_countries")
    if countries is None:
        countries = [raw["residency"]] if raw.get("residency") else []
    return {
        **raw,
        "kind": "percent" if kind.startswith("percent") else "fixed",
        "countries": [str(c) for c in countries],
        "starts": str(_first(raw, "starts_at", "valid_from", default="")),
        "ends": str(_first(raw, "ends_at", "valid_until", default="")),
        "active": bool(raw.get("active", True)),
    }


def slot(raw: dict[str, Any]) -> dict[str, Any]:
    label = str(raw.get("type", "")).lower()
    kind = "investor_matchmaking" if "matchmaking" in label else "founder_office_hours" if "office" in label else label
    available = raw.get("available")
    if available is None and raw.get("capacity") is not None:
        held = _first(raw, "held", "holds", default=0)
        available = max(0, _int(raw["capacity"]) - _int(raw.get("confirmed")) - _int(held))
    return {**raw, "slot_id": _first(raw, "slot_id", "id"), "time": _first(raw, "time", "start_time", default=""),
            "kind": kind, "available": _int(available)}


def faq(raw: dict[str, Any], index: int = 0) -> dict[str, Any]:
    return {**raw, "faq_id": _first(raw, "faq_id", "id", default=f"faq_{index + 1:02d}"),
            "question": _first(raw, "question", "q", default=""), "answer": _first(raw, "answer", "a", default="")}


def session(raw: dict[str, Any]) -> dict[str, Any]:
    application = raw.get("kind") == "application" or raw.get("status") == "application_required"
    return {**raw, "session_id": _first(raw, "session_id", "id"), "venue": _first(raw, "venue", "track", default=""),
            "kind": "application" if application else "confirmed"}


def event(raw: dict[str, Any]) -> dict[str, Any]:
    """Etkinlik kaydı (``GET /event``)."""
    location = str(raw.get("location", ""))
    return {**raw, "city": _first(raw, "city", default=location.split(",")[0].strip() or "İstanbul"),
            "timezone": _first(raw, "timezone", "time_zone", default="Europe/Istanbul")}


def feed_event(raw: dict[str, Any]) -> dict[str, Any]:
    """Olay akışındaki bir kayıt (``GET /events``). İç içe ``data``/``payload`` alanları üst düzeye açılır."""
    out = dict(raw)
    for nest in ("data", "payload"):
        for name, value in _dict(raw.get(nest)).items():
            out.setdefault(name, value)
    out["event_type"] = str(_first(raw, "event_type", "type", default=""))
    out["sequence"] = _int(_first(raw, "sequence", "seq", default=0))
    out["event_id"] = _first(raw, "event_id", "id", default=f"{out['event_type']}#{out['sequence']}")
    return out
