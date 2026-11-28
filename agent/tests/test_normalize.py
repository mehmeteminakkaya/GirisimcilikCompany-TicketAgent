"""Alan adı çevirici testleri.

Gerçek API'nin okuma yanıtlarında hangi alan adlarını kullandığı henüz doğrulanmadı. Bu testler,
sitenin canlı veri biçimi ("site") ile API dokümanındaki biçimin ("docs") ajan için aynı kayda
indiğini ve eksik ya da beklenmedik alanların ajanı bozmadığını güvenceye alır.
"""

from __future__ import annotations

import pytest

from fake_sandbox import FakeSandbox, dialects, seed
from kopru.domain.context import LeadContext
from kopru.kb import KnowledgeBase
from kopru.sandbox import SandboxClient, normalize

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------- iki biçim aynı kayda iner


def test_every_lead_normalizes_the_same_from_both_shapes() -> None:
    fields = ("lead_id", "name", "city", "country_code", "time_zone", "market", "segment", "interested_tier_id",
              "budget_usd", "deal_stage", "key_objection_type", "language", "student_verified", "permissions", "version")
    for record in seed.build_leads().values():
        site = normalize.lead(dialects.lead(record, "site"))
        docs = normalize.lead(dialects.lead(record, "docs"))
        assert {f: site[f] for f in fields} == {f: docs[f] for f in fields}
        assert site["lead_id"] == record["lead_id"] and site["country_code"] == record["country_code"]
        assert site["details"] == docs["details"]


def test_catalogue_normalizes_the_same_from_both_shapes() -> None:
    state = seed.build_state()
    for tier in state["tiers"].values():
        left = tier["capacity"] - tier["confirmed"] - tier["held"]
        availability = {"capacity": tier["capacity"], "confirmed": tier["confirmed"], "held": tier["held"],
                        "available": left, "state": "open"}
        site = normalize.tier(dialects.tier(tier, availability, "site"))
        docs = normalize.tier(dialects.tier(tier, availability, "docs"))
        assert site["tier_id"] == docs["tier_id"] == tier["tier_id"]
        assert site["availability"]["available"] == docs["availability"]["available"] == left
        assert site["price_usd"] == docs["price_usd"] and site["requires_approval"] == docs["requires_approval"]
    for campaign in state["campaigns"].values():
        site = normalize.campaign(dialects.campaign(campaign, True, "site"))
        docs = normalize.campaign(dialects.campaign(campaign, True, "docs"))
        assert (site["code"], site["kind"], site["countries"]) == (docs["code"], docs["kind"], docs["countries"])
    for session in state["agenda"]:
        site = normalize.session(dialects.session(session, "site"))
        docs = normalize.session(dialects.session(session, "docs"))
        assert (site["session_id"], site["kind"], site["venue"]) == (docs["session_id"], docs["kind"], docs["venue"])
    for slot in state["slots"].values():
        site, docs = normalize.slot(dialects.slot(slot, "site")), normalize.slot(dialects.slot(slot, "docs"))
        assert (site["slot_id"], site["kind"], site["time"], site["available"]) == (
            docs["slot_id"], docs["kind"], docs["time"], docs["available"])
    for index, entry in enumerate(state["faq"]):
        site = normalize.faq(dialects.faq(entry, index, "site"), index)
        docs = normalize.faq(dialects.faq(entry, index, "docs"), index)
        assert (site["faq_id"], site["question"], site["answer"]) == (docs["faq_id"], docs["question"], docs["answer"])
    site, docs = normalize.event(dialects.event(state["event"], "site")), normalize.event(dialects.event(state["event"], "docs"))
    assert (site["city"], site["timezone"], site["start_date"]) == (docs["city"], docs["timezone"], docs["start_date"])


# ---------------------------------------------------------------- canlı veride görülen özel durumlar


def test_lead_from_the_live_dataset_shape() -> None:
    raw = {
        "id": "lead_014", "name": "Elif Yılmaz",
        "location": {"city": "New York", "state": "NY", "country": "US", "time_zone": "America/New_York"},
        "preferred_language": "tr-TR", "segment": "founder", "interested_tier": "pass_founder", "budget_usd": 300,
        "permissions": {"voice": True, "whatsapp": True, "email": True, "opted_out_all": False,
                        "consent_source": "Fictional event interest form"},
        "deal_stage": "proposal_sent", "key_objection": "Investor matching expectations", "lead_market": "US",
        "student_verified": False, "notes": None, "version": 1,
        "details": {"role": "Co-founder", "primary_goal": "İstanbul’daki AI founder’larla ve yatırımcılarla tanışmak",
                    "objections": ["ABD’den uçuş masrafı", "Somut yatırımcı görüşmesi garantisi var mı?"]},
    }
    ctx = LeadContext.from_lead(raw)
    assert (ctx.lead_id, ctx.city, ctx.country_code, ctx.market, ctx.language) == ("lead_014", "New York", "US", "US", "tr")
    assert ctx.goal and ctx.goal_source == "crm" and ctx.crm_language == "tr-TR"
    assert {o["type"] for o in ctx.objections} == {"travel_cost", "investor_guarantee"}
    assert ctx.channel_open("voice") and ctx.budget_usd == 300


@pytest.mark.parametrize("details", ["$undefined", None, [], 7])
def test_empty_or_odd_details_do_not_break_the_context(details: object) -> None:
    ctx = LeadContext.from_lead({"id": "lead_001", "name": "Merve Kaya", "location": {"country": "US"},
                                 "preferred_language": "en-US", "key_objection": "Travel justification",
                                 "permissions": {"voice": True}, "details": details})
    assert ctx.goal is None and ctx.language == "en"
    assert [o["type"] for o in ctx.objections] == ["travel_cost"]


def test_unknown_values_are_kept_and_classified_safely() -> None:
    lead = normalize.lead({"lead_id": "lead_x", "key_objection": "Not sure the travel budget will be approved",
                           "preferred_language": None, "permissions": None})
    assert lead["key_objection_type"] == "Not sure the travel budget will be approved" and lead["language"] is None
    ctx = LeadContext.from_lead(lead)
    assert ctx.objections[0]["type"] == "travel_cost" and ctx.objections[0]["text"].startswith("Not sure")
    assert ctx.language == "tr" and ctx.permissions == {}
    assert normalize.tier({"id": "pass_x", "name": "X", "price_usd": 10})["availability"] == {}
    assert normalize.slot({"id": "meet_09", "type": "Something else"})["available"] == 0


def test_stock_states_and_campaign_fields() -> None:
    assert normalize.tier({"id": "t", "capacity": 100, "confirmed": 100, "held": 0})["availability"]["state"] == "sold_out"
    assert normalize.tier({"id": "t", "capacity": 100, "confirmed": 91, "held": 0})["availability"]["state"] == "last_seats"
    assert normalize.tier({"id": "t", "capacity": 100, "confirmed": 85, "held": 0})["availability"]["state"] == "limited"
    assert normalize.tier({"id": "t", "capacity": 100, "confirmed": 10, "held": 5})["availability"]["available"] == 85
    live = normalize.campaign({"code": "EARLY20", "discount_type": "percentage", "value": 20,
                               "eligible_residence_countries": [], "starts_at": "2026-10-31T21:00:00.000Z",
                               "ends_at": "2027-02-28T20:59:59.000Z"})
    assert (live["kind"], live["countries"], live["active"]) == ("percent", [], True)
    assert normalize.campaign({"code": "X", "discount_type": "fixed_usd", "value": 40})["kind"] == "fixed"


def test_feed_events_are_flattened_and_always_have_an_id() -> None:
    nested = normalize.feed_event({"id": "evt_1", "type": "customer.approved", "seq": 7,
                                   "data": {"lead_id": "lead_014", "quote_id": "q1", "approval_id": "apr_1"}})
    assert (nested["event_id"], nested["event_type"], nested["sequence"]) == ("evt_1", "customer.approved", 7)
    assert (nested["lead_id"], nested["quote_id"], nested["approval_id"]) == ("lead_014", "q1", "apr_1")
    flat = normalize.feed_event({"event_id": "evt_2", "event_type": "message.received", "sequence": 8, "lead_id": "lead_001"})
    assert flat["event_id"] == "evt_2" and flat["lead_id"] == "lead_001"
    assert normalize.feed_event({"event_type": "x.y", "sequence": 3})["event_id"] == "x.y#3"


def test_crm_labels_round_trip() -> None:
    for kind in ("online_value", "investor_guarantee", "eligibility", "travel_cost", "price", "schedule"):
        label = normalize.objection_label(kind)
        assert normalize.lead({"lead_id": "l", "key_objection": label})["key_objection_type"] == kind
    assert normalize.language_tag("tr", "tr-TR") == "tr-TR" and normalize.language_tag("en", "tr-TR") == "en-US"
    assert normalize.language_tag("tr", "tr") == "tr" and normalize.language_tag("en", None) == "en-US"


# ---------------------------------------------------------------- bilgi bankası iki biçimde de aynı


async def test_campaign_candidates_follow_event_local_dates(client: SandboxClient) -> None:
    kb = await KnowledgeBase.load(client)

    def codes(country: str, day: str) -> list[str]:
        return [c["code"] for c in kb.candidate_campaigns(country, "pass_founder", day)]

    assert codes("US", "2026-11-28") == ["EARLY20", "USFOUNDER40"]  # büyük indirim önce
    assert codes("DE", "2026-11-28") == ["EARLY20"]
    assert codes("US", "2027-02-28") == ["EARLY20", "USFOUNDER40"]  # son gün (İstanbul saatiyle) hâlâ geçerli
    assert codes("US", "2027-03-01") == ["USFOUNDER40"]
    assert codes("US", "2027-03-16") == [] and codes("US", "2026-10-31") == []
    assert kb.candidate_campaigns("US", "pass_community", "2026-11-28") == []
    assert kb.campaign_until_text("EARLY20", "tr") == "28 Şubat 2027"
    assert kb.campaign_until_text("USFOUNDER40", "en") == "15 March 2027"


async def test_knowledge_base_reads_the_same_facts(client: SandboxClient, fake: FakeSandbox) -> None:
    kb = await KnowledgeBase.load(client)
    assert set(kb.tiers) == {"pass_student", "pass_founder", "pass_investor", "pass_community"}
    assert kb.list_price("pass_founder") == 289 and kb.available("pass_founder") == 128
    assert kb.requires_approval("pass_investor") and not kb.requires_approval("pass_community")
    assert kb.dates_text("tr") == "15–16 Mayıs 2027" and kb.hold_minutes == 15
    assert "garanti" in kb.faq_for("guarantee")["answer"] and kb.faq_for("refund")["faq_id"] == "faq_10"
    assert [s["slot_id"] for s in kb.open_slots("investor_matchmaking")] == ["meet_01"]
    assert [s["slot_id"] for s in kb.open_slots("founder_office_hours")] == ["meet_03"]
    assert kb.slot_text(kb.open_slots("investor_matchmaking")[0], "tr") == "15 Mayıs 15:00"
    sessions = kb.sessions_for("pass_founder")
    assert sessions[0]["title"] == "Founder Office Hours" and sessions[0]["kind"] == "application"
    assert kb.day("2026-10-31T21:00:00.000Z") == "2026-11-01"
    assert fake.dialect in ("site", "docs")
