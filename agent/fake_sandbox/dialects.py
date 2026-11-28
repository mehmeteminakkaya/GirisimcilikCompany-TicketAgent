"""Sahte sandbox'ın okuma yanıtlarındaki alan adları ("lehçeler").

Gerçek API'nin okuma yanıtlarında hangi alan adlarını kullandığı henüz doğrulanmadı. İki aday var:

- ``site``: hackathon sitesinin canlı veri kümesindeki biçim (``id``, ``location``, ``q``/``a``,
  ``discount_type``, ``start_time``). Varsayılan budur.
- ``docs``: API dokümanındaki örneklerden çıkarılan biçim (``lead_id``, ``tier_id``,
  ``question``/``answer``, iç içe ``availability``).

Quote, hold, sipariş, mesaj ve simülasyon yanıtları dokümanda örnekleriyle verildiği için iki
lehçede de aynıdır. Testler iki lehçede de koşar; ajan ikisinde de aynı davranmalıdır.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

DIALECTS = ("site", "docs")
# ``lean``: gerçek sandbox'ın 28 Kasım 2026 akşamından itibaren döndürdüğü lead kaydı. İzinler, aşama,
# bütçe, itiraz ve ayrıntılar lead kaydında yok; izin ve aşama yalnızca run durumunda. Diğer kayıtlar
# ``site`` biçimindedir. Ayrı bir test kümesiyle sınanır (tests/test_lean_leads.py).
KNOWN = DIALECTS + ("lean",)
_ISTANBUL = timezone(timedelta(hours=3))


def _local_date(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(_ISTANBUL).date().isoformat()


def lead(record: dict[str, Any], dialect: str) -> dict[str, Any]:
    r = {k: v for k, v in record.items() if not k.startswith("_")}
    if dialect == "docs":
        return r
    if dialect == "lean":
        return {
            "id": r["lead_id"], "name": r["name"],
            "location": {"city": r["city"], "state": r["state"], "country": r["country_code"], "time_zone": None},
            "segment": r["segment"], "interested_tier": r["interested_tier_id"],
            "preferred_language": r["preferred_language"], "also_speaks": r["also_speaks"], "source": r["source"],
            "consent_source": "Fictional event interest form",
            "contact": {"email": r["email"], "phone_display": r["phone_display"],
                        "virtual_whatsapp_id": r["virtual_whatsapp_id"]},
            "version": r["version"],
        }
    return {
        "id": r["lead_id"],
        "name": r["name"],
        "location": {"city": r["city"], "state": r["state"], "country": r["country_code"], "time_zone": r["time_zone"]},
        "preferred_language": r["preferred_language"],
        "also_speaks": r["also_speaks"],
        "segment": r["segment"],
        "interested_tier": r["interested_tier_id"],
        "budget_usd": r["budget_usd"],
        "source": r["source"],
        "contact": {"email": r["email"], "phone_display": r["phone_display"],
                    "virtual_whatsapp_id": r["virtual_whatsapp_id"]},
        "permissions": dict(r["permissions"]),
        "deal_stage": r["deal_stage"],
        "last_touch_at": r["last_touch_at"],
        "next_action": r["next_action"],
        "key_objection": r["key_objection"],
        "intent_score": r["intent_score"],
        "lead_market": r["market"],
        "student_verified": r["student_verified"],
        "notes": r["notes"],
        "details": r["details"],
        "version": r["version"],
    }


def tier(record: dict[str, Any], availability: dict[str, Any], dialect: str) -> dict[str, Any]:
    base = {k: record[k] for k in ("name", "price_usd", "eligibility", "includes", "excludes", "requires_approval")}
    if dialect == "docs":
        return {"tier_id": record["tier_id"], **base, "availability": availability}
    return {"id": record["tier_id"], **base, "capacity": record["capacity"], "confirmed": record["confirmed"],
            "held": record["held"]}


def campaign(record: dict[str, Any], active: bool, dialect: str) -> dict[str, Any]:
    if dialect == "docs":
        countries = record["eligible_residence_countries"]
        return {
            "code": record["code"], "name": record["name"],
            "type": "percent" if record["discount_type"] == "percentage" else "fixed", "value": record["value"],
            "eligible_tiers": record["eligible_tiers"], "residency": countries[0] if countries else None,
            "valid_from": _local_date(record["starts_at"]), "valid_until": _local_date(record["ends_at"]),
            "code_required": record["requires_code"], "max_per_person": record["max_per_lead"],
            "combinable": record["combinable"], "active": active,
        }
    return {**record, "active": active}


def session(record: dict[str, Any], dialect: str) -> dict[str, Any]:
    if dialect == "docs":
        return {
            "session_id": record["id"], "date": record["date"], "start": record["start"], "end": record["end"],
            "title": record["title"], "venue": record["track"], "access": record["access"],
            "registered": record["registered"], "capacity": record["capacity"],
            "kind": "application" if record["status"] == "application_required" else "confirmed",
        }
    return dict(record)


def slot(record: dict[str, Any], dialect: str) -> dict[str, Any]:
    available = record["capacity"] - record["confirmed"] - record["holds"]
    if dialect == "docs":
        kind = "investor_matchmaking" if "matchmaking" in record["type"].lower() else "founder_office_hours"
        return {"slot_id": record["id"], "date": record["date"], "time": record["start_time"], "type": kind,
                "capacity": record["capacity"], "confirmed": record["confirmed"], "held": record["holds"],
                "available": available}
    return {**record, "available": available}


def faq(record: dict[str, Any], index: int, dialect: str) -> dict[str, Any]:
    if dialect == "docs":
        return {"faq_id": f"faq_{index + 1:02d}", "category": record["category"], "question": record["q"],
                "answer": record["a"]}
    return dict(record)


def event(record: dict[str, Any], dialect: str) -> dict[str, Any]:
    if dialect == "docs":
        city, _, country = record["location"].partition(", ")
        return {
            "event_id": record["id"], "name": record["name"], "tagline": record["tagline"],
            "organizer": record["organizer"], "start_date": record["start_date"], "end_date": record["end_date"],
            "city": city, "country": country, "venue": record["venue"], "languages": record["languages"],
            "currency": record["pricing_currency"], "timezone": record["time_zone"], "themes": record["pillars"],
            "audience": record["audience"], "not_guaranteed": record["not_guaranteed"],
        }
    return dict(record)
