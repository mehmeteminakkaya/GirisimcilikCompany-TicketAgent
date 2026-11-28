"""İstemci ve sahte sandbox sözleşme testleri (plan/EK-A, A3–A5, A11)."""

from __future__ import annotations

import pytest

from fake_sandbox import FakeSandbox
from kopru.config import REAL_BASE_URL, Settings
from kopru.domain import keys
from kopru.sandbox import EgressBlocked, OfflineLockError, SandboxClient, SandboxError, SandboxUnavailable

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------- çevrimdışı kilit


def test_real_sandbox_is_locked_by_default() -> None:
    with pytest.raises(OfflineLockError):
        SandboxClient(Settings(sandbox_base_url=REAL_BASE_URL, sandbox_api_key="sbx_team_x"))


def test_real_sandbox_needs_key_even_when_unlocked() -> None:
    with pytest.raises(OfflineLockError):
        SandboxClient(Settings(sandbox_base_url=REAL_BASE_URL, allow_real_sandbox=True))


def test_unknown_host_is_blocked() -> None:
    with pytest.raises(EgressBlocked):
        SandboxClient(Settings(sandbox_base_url="https://example.com/api/v1", allow_real_sandbox=True, sandbox_api_key="k"))


def test_fake_host_requires_in_memory_transport() -> None:
    with pytest.raises(OfflineLockError):
        SandboxClient(Settings())


async def test_absolute_urls_are_rejected(client: SandboxClient) -> None:
    with pytest.raises(EgressBlocked):
        await client._request("GET", "https://example.com/steal")


async def test_writes_require_idempotency_key(client: SandboxClient) -> None:
    with pytest.raises(ValueError):
        await client._request("POST", "quotes", json={})


# ---------------------------------------------------------------- fiyat ve kampanya


async def test_quote_matrix_matches_site(client: SandboxClient) -> None:
    us = await client.create_quote("lead_014", "pass_founder", key="t1", campaign_code="EARLY20")
    assert us["final_price_usd"] == 231.2 and us["base_price_usd"] == 289
    assert {c["code"] for c in us["eligible_campaigns"]} == {"EARLY20", "USFOUNDER40"}
    us40 = await client.create_quote("lead_014", "pass_founder", key="t2", campaign_code="USFOUNDER40")
    assert us40["final_price_usd"] == 249
    eu = await client.create_quote("lead_004", "pass_founder", key="t3")
    assert eu["final_price_usd"] == 289
    assert [c["code"] for c in eu["eligible_campaigns"]] == ["EARLY20"]
    investor = await client.create_quote("lead_002", "pass_investor", key="t4")
    assert investor["final_price_usd"] == 549 and investor["eligible_campaigns"] == []


async def test_campaign_rules(client: SandboxClient) -> None:
    with pytest.raises(SandboxError) as not_us:
        await client.create_quote("lead_004", "pass_founder", key="c1", campaign_code="USFOUNDER40")
    assert not_us.value.code == "CAMPAIGN_NOT_ELIGIBLE"
    assert not_us.value.details["reasons"]
    with pytest.raises(SandboxError) as combine:
        await client._request(
            "POST", "quotes", key="c2",
            json={"lead_id": "lead_014", "tier_id": "pass_founder", "campaign_code": ["EARLY20", "USFOUNDER40"]},
        )
    assert combine.value.code == "DISCOUNT_NOT_COMBINABLE"
    with pytest.raises(SandboxError) as wrong_tier:
        await client.create_quote("lead_003", "pass_investor", key="c3")
    assert wrong_tier.value.code == "ELIGIBILITY_NOT_MET"


async def test_campaign_expires_with_clock(client: SandboxClient, fake: FakeSandbox) -> None:
    fake.advance_clock(days=110)  # 2027-03-11: EARLY20 bitti, USFOUNDER40 sürüyor
    quote = await client.create_quote("lead_014", "pass_founder", key="x1")
    assert [c["code"] for c in quote["eligible_campaigns"]] == ["USFOUNDER40"]
    with pytest.raises(SandboxError) as expired:
        await client.create_quote("lead_014", "pass_founder", key="x2", campaign_code="EARLY20")
    assert expired.value.code == "CAMPAIGN_NOT_ELIGIBLE"


# ---------------------------------------------------------------- idempotency


async def test_same_key_same_body_replays(client: SandboxClient, fake: FakeSandbox) -> None:
    first = await client.create_quote("lead_014", "pass_founder", key="k1")
    again = await client.create_quote("lead_014", "pass_founder", key="k1")
    assert first["quote_id"] == again["quote_id"]
    assert len(fake.quotes) == 1


async def test_same_key_different_body_conflicts(client: SandboxClient) -> None:
    await client.create_quote("lead_014", "pass_founder", key="k2")
    with pytest.raises(SandboxError) as err:
        await client.create_quote("lead_001", "pass_founder", key="k2")
    assert err.value.code == "IDEMPOTENCY_CONFLICT"


async def test_errors_are_not_stored(client: SandboxClient, fake: FakeSandbox) -> None:
    fake.arm("holds.create", "sold_out")
    quote = await client.create_quote("lead_014", "pass_founder", key="e1")
    with pytest.raises(SandboxError) as err:
        await client.create_hold(quote["quote_id"], key="e2")
    assert err.value.code == "TIER_SOLD_OUT"
    hold = await client.create_hold(quote["quote_id"], key="e2")  # aynı anahtarla yeniden
    assert hold["state"] == "active"


# ---------------------------------------------------------------- sipariş kuralları


async def test_confirm_requires_customer_approval(client: SandboxClient, fake: FakeSandbox) -> None:
    quote = await client.create_quote("lead_014", "pass_founder", key="o1", campaign_code="EARLY20")
    hold = await client.create_hold(quote["quote_id"], key=keys.hold_key(quote["quote_id"]))
    with pytest.raises(SandboxError) as err:
        await client.confirm_order(quote["quote_id"], hold["hold_id"], key="o3")
    assert err.value.code == "GUEST_CONFIRMATION_MISSING"
    fake.record_approval("lead_014", quote["quote_id"])
    order = await client.confirm_order(quote["quote_id"], hold["hold_id"], key="o3")
    assert order["state"] == "confirmed_mock" and order["amount_usd"] == 231.2
    assert order["payment_status"] == "not_charged"
    assert fake.leads["lead_014"]["deal_stage"] == "booked"


async def test_lost_confirm_response_yields_single_order(client: SandboxClient, fake: FakeSandbox) -> None:
    quote = await client.create_quote("lead_014", "pass_founder", key="l1")
    hold = await client.create_hold(quote["quote_id"], key="l2")
    fake.record_approval("lead_014", quote["quote_id"])
    fake.arm("orders.confirm.response", "timeout")
    order = await client.confirm_order(quote["quote_id"], hold["hold_id"], key="l3")
    assert order["state"] == "confirmed_mock"
    assert len(fake.orders) == 1


async def test_hold_expires_after_15_minutes(client: SandboxClient, fake: FakeSandbox) -> None:
    quote = await client.create_quote("lead_014", "pass_founder", key="h1")
    hold = await client.create_hold(quote["quote_id"], key="h2")
    fake.record_approval("lead_014", quote["quote_id"])
    fake.advance_clock(minutes=16)
    with pytest.raises(SandboxError) as err:
        await client.confirm_order(quote["quote_id"], hold["hold_id"], key="h3")
    assert err.value.code == "HOLD_EXPIRED"


async def test_price_change_makes_quote_stale(client: SandboxClient, fake: FakeSandbox) -> None:
    quote = await client.create_quote("lead_014", "pass_founder", key="s1")
    fake.bump_business_version(pass_founder=309)
    with pytest.raises(SandboxError) as err:
        await client.create_hold(quote["quote_id"], key="s2")
    assert err.value.code == "QUOTE_STALE"
    assert client.business_version == "2"


async def test_approval_tier_is_pending(client: SandboxClient, fake: FakeSandbox) -> None:
    quote = await client.create_quote("lead_023", "pass_student", key="p1")
    hold = await client.create_hold(quote["quote_id"], key="p2")
    fake.record_approval("lead_023", quote["quote_id"])
    order = await client.confirm_order(quote["quote_id"], hold["hold_id"], key="p3")
    assert order["state"] == "pending_approval"
    assert fake.leads["lead_023"]["deal_stage"] != "booked"


# ---------------------------------------------------------------- izin


async def test_opted_out_lead_is_blocked_and_audited(client: SandboxClient, fake: FakeSandbox) -> None:
    with pytest.raises(SandboxError) as err:
        await client.send_message("lead_009", "whatsapp", "Merhaba", key="z1")
    assert err.value.code == "OPTED_OUT" and err.value.is_consent
    assert fake.audit and fake.audit[0]["lead_id"] == "lead_009"


async def test_missing_voice_consent(client: SandboxClient) -> None:
    with pytest.raises(SandboxError) as err:
        await client.start_simulation("lead_016", key="z2")
    assert err.value.code == "CHANNEL_CONSENT_REQUIRED"


# ---------------------------------------------------------------- dayanıklılık


async def test_retries_on_429_and_503(client: SandboxClient, fake: FakeSandbox) -> None:
    fake.arm("http", "status", count=2, status=429, code="RATE_LIMITED", path="/tickets")
    fake.arm("http", "status", count=1, status=503, code="TEMPORARILY_OVERLOADED", path="/tickets")
    tickets = await client.tickets()
    assert len(tickets) == 4
    assert client.throttle_count == 2


async def test_gives_up_after_attempts(client: SandboxClient, fake: FakeSandbox) -> None:
    fake.arm("http", "timeout", count=10, path="/faq")
    with pytest.raises(SandboxUnavailable):
        await client.faq()


async def test_lead_patch_rules(client: SandboxClient) -> None:
    lead = await client.lead("lead_014")
    assert lead.etag == "1"
    patched = await client.patch_lead("lead_014", {"budget_usd": 320}, key="pa1", if_match=lead.etag)
    assert patched.etag == "2"
    with pytest.raises(SandboxError) as stale:
        await client.patch_lead("lead_014", {"notes": "x"}, key="pa2", if_match="1")
    assert stale.value.code == "PRECONDITION_FAILED"
    with pytest.raises(SandboxError) as backward:
        await client.patch_lead("lead_014", {"deal_stage": "contacted"}, key="pa3")
    assert backward.value.code == "VALIDATION_ERROR"
    with pytest.raises(SandboxError) as protected:
        await client.patch_lead("lead_014", {"segment": "investor"}, key="pa4")
    assert protected.value.code == "FIELD_NOT_WRITABLE"


async def test_events_cursor_and_duplicates(client: SandboxClient, fake: FakeSandbox) -> None:
    await client.create_quote("lead_014", "pass_founder", key="ev1")
    page = await client.events()
    assert [e["event_type"] for e in page["data"]] == ["quote.created"]
    empty = await client.events(after=page["next_cursor"])
    assert empty["data"] == []
    fake.arm("event.delivery", "duplicate", repeat=1)
    dup = await client.events(after=page["next_cursor"])
    assert [e["event_id"] for e in dup["data"]] == [page["data"][0]["event_id"]]
