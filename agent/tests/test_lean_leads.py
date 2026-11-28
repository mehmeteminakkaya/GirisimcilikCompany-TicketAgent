"""Gerçek sandbox'ın 28 Kasım 2026 akşamından beri döndürdüğü yalın lead kaydı.

Lead kaydında izinler, aşama, bütçe, itiraz ve ayrıntılar yok; izin ve aşama yalnızca run durumunda
(``/runs/{run_id}/state``). Ajan izni oradan okumalı, CRM'de bulunmayan bilgiyi (bütçe, hedef) konuşmada
öğrenmeli ve izin bilgisine ulaşamıyorsa hiç temas etmemeli.
"""

from __future__ import annotations

import httpx
import pytest

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from kopru.config import Settings
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import active_orders, agent_messages, all_agent_texts, assert_clean, contact_requests

pytestmark = pytest.mark.anyio


async def _no_sleep(_: float) -> None:
    return None


@pytest.fixture
def fake() -> FakeSandbox:
    return FakeSandbox(dialect="lean")


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


@pytest.fixture
def agent(client: SandboxClient, store: Store) -> Agent:
    return Agent(client, store, Settings(mode="targeted", db_path=":memory:"))


def script(fake: FakeSandbox, lead_id: str, **kwargs) -> ScriptedCustomer:
    customer = ScriptedCustomer(BuyerScript(**kwargs))
    fake.set_customer(lead_id, customer)
    return customer


async def test_lean_lead_record_is_completed_from_run_state(client: SandboxClient) -> None:
    lead = (await client.lead("lead_016")).data
    wanted = {"voice": False, "whatsapp": True, "email": True, "opted_out_all": False}
    assert {k: lead["permissions"].get(k) for k in wanted} == wanted
    assert lead["deal_stage"] and lead["lead_id"] == "lead_016" and lead["country_code"]
    by_id = {x["lead_id"]: x for x in await client.leads()}
    assert by_id["lead_009"]["permissions"]["opted_out_all"] is True
    assert by_id["lead_010"]["deal_stage"] == "booked"


@pytest.mark.parametrize("buy_channel", ["voice", "whatsapp", "email"])
@pytest.mark.parametrize("language", ["tr", "en"])
async def test_purchase_works_without_crm_budget_or_goal(
    agent: Agent, fake: FakeSandbox, store: Store, buy_channel: str, language: str
) -> None:
    customer = script(fake, "lead_014", objections=("travel_cost", "investor_guarantee"), buy_channel=buy_channel,
                      language=language)
    await agent.run_lead("lead_014")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2 and not customer.saw_wrong_price
    assert fake.leads["lead_014"]["deal_stage"] == "booked"
    assert_clean(store, fake)


async def test_opted_out_lead_is_never_contacted(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    await agent.run_lead("lead_009")
    assert contact_requests(fake) == [] and fake.audit == []
    assert not [r for r in fake.requests if r[0] in ("POST", "PATCH", "DELETE")]


async def test_lead_without_voice_consent_starts_on_whatsapp(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_016", buy_channel="whatsapp")
    await agent.run_lead("lead_016")
    assert not fake.sims and ("POST", "/simulations/start") not in fake.requests
    assert agent_messages(fake, "lead_016", "whatsapp") and len(active_orders(fake, "lead_016")) == 1
    assert_clean(store, fake)


async def test_booked_lead_is_not_sold_to_again(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    await agent.run_lead("lead_010")
    assert not active_orders(fake, "lead_010") or len(active_orders(fake, "lead_010")) <= 1
    assert_clean(store, fake)


async def test_no_contact_when_permissions_cannot_be_read(fake: FakeSandbox, store: Store) -> None:
    """Run durumu okunamıyorsa izin bilinmiyor demektir: ajan kimseye ulaşmaz."""

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/state"):
            return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "state", "retryable": False}})
        return await fake.handle(request)

    client = SandboxClient(Settings(), transport=httpx.MockTransport(handler), sleep=_no_sleep)
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"))
    script(fake, "lead_014")
    await agent.run_lead("lead_014")
    assert contact_requests(fake) == [] and not active_orders(fake, "lead_014")
    await client.aclose()


async def test_autopilot_over_all_lean_leads(fake: FakeSandbox, store: Store) -> None:
    client = SandboxClient(Settings(), transport=fake.transport(), sleep=_no_sleep)
    agent = Agent(client, store, Settings(mode="autopilot", max_parallel_leads=4))
    report = await agent.run_all()
    assert report["skipped"]["lead_009"] == "opt_out" and report["skipped"]["lead_010"] == "stage_booked"
    assert not [m for m in fake.messages.values() if m["lead_id"] == "lead_009"]
    assert not [s for s in fake.sims.values() if s["lead_id"] in ("lead_009", "lead_016", "lead_019")]
    for lead_id in report["started"]:
        assert len(active_orders(fake, lead_id)) <= 1, lead_id
        assert all_agent_texts(fake, lead_id), lead_id
    assert len(fake.orders) == len(report["started"])
    assert_clean(store, fake)
    await client.aclose()
