"""Kaos ve çökme testleri (plan/EK-A, A9; plan/EK-C, C6 dayanıklılık senaryoları).

Her testte bir şey bilerek bozulur: olaylar tekrarlanır, yanıt kaybolur, fiyat değişir,
hold süresi dolar veya süreç işlemin ortasında ölür. Beklenti hep aynıdır: tek sipariş,
çift mesaj yok, müşteriye yanlış bilgi yok.
"""

from __future__ import annotations

import httpx
import pytest

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from kopru.config import Settings
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import active_orders, activities, agent_messages, all_agent_texts, assert_clean, voice_turns

pytestmark = pytest.mark.anyio


async def _no_sleep(_: float) -> None:
    return None


class Crash(BaseException):
    """Sürecin aniden ölmesini taklit eder (Exception değil: hiçbir yerde yakalanmaz)."""


def crashing_transport(fake: FakeSandbox, method: str, path: str, nth: int = 1) -> httpx.MockTransport:
    """İstek sunucuda işlendikten SONRA, yanıt dönmeden süreci öldürür."""
    seen = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal seen
        response = await fake.handle(request)
        if request.method == method and request.url.path.removeprefix("/api/v1") == path:
            seen += 1
            if seen == nth:
                raise Crash(f"{method} {path}")
        return response

    return httpx.MockTransport(handler)


def new_agent(fake: FakeSandbox, store: Store, transport: httpx.MockTransport | None = None, mode: str = "targeted") -> Agent:
    client = SandboxClient(Settings(), transport=transport or fake.transport(), sleep=_no_sleep)
    return Agent(client, store, Settings(mode=mode))


def buyer(fake: FakeSandbox, lead_id: str, **kwargs) -> ScriptedCustomer:
    customer = ScriptedCustomer(BuyerScript(**kwargs))
    fake.set_customer(lead_id, customer)
    return customer


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


JOURNEY = dict(objections=("investor_guarantee", "travel_cost"), buy_channel="whatsapp", wants_email_program=True)


async def _baseline(dialect: str) -> tuple[int, int]:
    """Hatasız koşuda lead_014 için giden mesaj ve ses turu sayısı."""
    fake, store = FakeSandbox(dialect=dialect), Store(":memory:")
    buyer(fake, "lead_014", **JOURNEY)
    await new_agent(fake, store).run_lead("lead_014")
    return len(agent_messages(fake, "lead_014")), len(voice_turns(fake, "lead_014"))


# ---------------------------------------------------------------- olay teslimi


@pytest.mark.parametrize("kind", ["duplicate", "reorder", "delay"])
async def test_event_delivery_faults_change_nothing(fake: FakeSandbox, store: Store, kind: str) -> None:
    expected_messages, expected_turns = await _baseline(fake.dialect)
    buyer(fake, "lead_014", **JOURNEY)
    fake.arm("event.delivery", kind, count=40, repeat=3, hold_back=1)
    await new_agent(fake, store).run_lead("lead_014")
    assert len(active_orders(fake, "lead_014")) == 1
    assert len(agent_messages(fake, "lead_014")) == expected_messages  # çift mesaj yok, eksik mesaj yok
    assert len(voice_turns(fake, "lead_014")) == expected_turns
    assert_clean(store, fake)


# ---------------------------------------------------------------- sipariş güvenilirliği


async def test_lost_confirm_response_in_full_flow(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_014", **JOURNEY)
    fake.arm("orders.confirm.response", "timeout")
    await new_agent(fake, store).run_lead("lead_014")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2
    assert sum("Siparişiniz kaydedildi" in m["text"] for m in agent_messages(fake, "lead_014", "whatsapp")) == 1
    assert_clean(store, fake)


async def test_double_yes_creates_single_order(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_001", double_yes=True)
    await new_agent(fake, store).run_lead("lead_001")
    assert len(active_orders(fake, "lead_001")) == 1
    assert_clean(store, fake)


async def test_sold_out_at_hold_means_no_order_and_honest_message(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_001")
    fake.arm("holds.create", "sold_out", count=5)
    await new_agent(fake, store).run_lead("lead_001")
    assert not active_orders(fake, "lead_001")
    texts = " ".join(all_agent_texts(fake, "lead_001"))
    assert "dolu görünüyor" in texts and "Siparişiniz kaydedildi" not in texts and "ayırdım" not in texts
    assert activities(fake, "lead_001", "follow_up_task")
    assert_clean(store, fake)


async def test_price_change_between_offer_and_confirm(fake: FakeSandbox, store: Store) -> None:
    """Teklif ile onay arasında iş sürümü değişir: yeni fiyat söylenir, onay yeni fiyata alınır."""

    class Bumper(ScriptedCustomer):
        bumped = False

        def reply(self, agent_text, channel, view):
            out = super().reply(agent_text, channel, view)
            if out.text == self.say("intent") and not self.bumped:
                type(self).bumped = True
                fake.bump_business_version(pass_founder=309)
            return out

    customer = Bumper(BuyerScript())
    fake.set_customer("lead_001", customer)
    await new_agent(fake, store).run_lead("lead_001")
    orders = active_orders(fake, "lead_001")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 247.2  # 309 * 0,8
    texts = " ".join(all_agent_texts(fake, "lead_001"))
    assert "Fiyat güncellendi" in texts and "$247.20" in texts
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


async def test_hold_expires_before_customer_says_yes(fake: FakeSandbox, store: Store) -> None:
    class Slow(ScriptedCustomer):
        def reply(self, agent_text, channel, view):
            out = super().reply(agent_text, channel, view)
            if out.text == self.say("intent"):  # bu müşteri onayı yalnızca onay sorusunda verir
                out.approve, self.approved = False, False
            elif out.approve:
                fake.advance_clock(minutes=16)  # onay geldi ama hold'un süresi doldu
            return out

    fake.set_customer("lead_001", Slow(BuyerScript()))
    await new_agent(fake, store).run_lead("lead_001")
    orders = active_orders(fake, "lead_001")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2
    assert sum(1 for h in fake.holds.values() if h["state"] == "expired") == 1
    assert_clean(store, fake)


async def test_rate_limit_storm_still_completes(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_001")
    for path in ("/quotes", "/ticket-holds", "/orders/confirm", "/messages", "/events", "/leads/lead_001"):
        fake.arm("http", "status", count=2, status=429, code="RATE_LIMITED", path=path)
        fake.arm("http", "status", count=1, status=503, code="TEMPORARILY_OVERLOADED", path=path)
    agent = new_agent(fake, store)
    await agent.run_lead("lead_001")
    assert len(active_orders(fake, "lead_001")) == 1
    assert agent.client.throttle_count >= 10
    assert_clean(store, fake)


async def test_one_rejected_crm_field_does_not_lose_the_rest(
    fake: FakeSandbox, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sunucu tek bir alanı reddederse (burada geçersiz dil etiketi) kalan alanlar yine yazılır ve
    reddedilen alan bir daha gönderilmez."""
    from kopru.sandbox import normalize

    monkeypatch.setattr(normalize, "language_tag", lambda lang, previous=None: "turkce")
    buyer(fake, "lead_001", objections=("travel_cost",))
    await new_agent(fake, store).run_lead("lead_001")
    lead = fake.leads["lead_001"]
    assert lead["deal_stage"] == "booked" and "öneri:" in lead["notes"] and lead["key_objection"] == "Travel justification"
    assert lead["preferred_language"] == "tr-TR"  # reddedilen değer kayda geçmedi
    rejections = store.traces(kind="crm_field_rejected")
    assert len(rejections) == 1 and rejections[0]["fields"] == ["preferred_language"]
    assert len(active_orders(fake, "lead_001")) == 1


# ---------------------------------------------------------------- çökme ve kurtarma


@pytest.mark.parametrize(
    "method,path,nth",
    [
        ("POST", "/quotes", 1),            # K1
        ("POST", "/ticket-holds", 1),      # K2
        ("POST", "/messages", 1),          # K4: görüşme sonrası özet
        ("POST", "/messages", 3),          # K4: onay sorusu
        ("POST", "/orders/confirm", 1),    # K5
        ("POST", "/messages", 4),          # K6: sipariş bildirimi
        ("POST", "/activities", 1),
        ("PATCH", "/leads/lead_014", 1),
    ],
)
async def test_crash_then_recover_keeps_single_effects(fake: FakeSandbox, store: Store, method: str, path: str, nth: int) -> None:
    expected_messages, _ = await _baseline(fake.dialect)
    buyer(fake, "lead_014", **JOURNEY)
    with pytest.raises(Crash):
        await new_agent(fake, store, crashing_transport(fake, method, path, nth)).run_lead("lead_014")
    # Süreç yeniden başlar: aynı depo, yeni ajan.
    await new_agent(fake, store).recover()
    assert len(active_orders(fake, "lead_014")) == 1
    assert len(agent_messages(fake, "lead_014")) == expected_messages
    assert sum("Siparişiniz kaydedildi" in m["text"] for m in agent_messages(fake, "lead_014", "whatsapp")) == 1
    assert_clean(store, fake)


async def test_crash_in_the_middle_of_a_voice_call(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_001")
    sim_turn = None

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal sim_turn
        response = await fake.handle(request)
        if request.method == "POST" and request.url.path.endswith("/turns"):
            sim_turn = (sim_turn or 0) + 1
            if sim_turn == 2:
                raise Crash("voice turn")
        return response

    with pytest.raises(Crash):
        await new_agent(fake, store, httpx.MockTransport(handler)).run_lead("lead_001")
    await new_agent(fake, store).recover()
    assert len(fake.sims) == 1  # aynı oturum sürdürüldü, yenisi açılmadı
    assert [s["state"] for s in fake.sims.values()] == ["completed"]
    assert len(active_orders(fake, "lead_001")) == 1
    turns = voice_turns(fake, "lead_001")
    assert len(turns) == len(set(turns))  # aynı cümle iki kez söylenmedi
    assert_clean(store, fake)


# ---------------------------------------------------------------- run değişimi ve otomatik mod


async def test_run_reset_starts_clean(fake: FakeSandbox, store: Store) -> None:
    buyer(fake, "lead_001")
    agent = new_agent(fake, store)
    await agent.run_lead("lead_001")
    assert len(active_orders(fake, "lead_001")) == 1
    first_key = agent.run_key
    fake.reset()  # jüri akışındaki "Reset": her şey başlangıç durumuna döner
    buyer(fake, "lead_001")
    await agent.run_lead("lead_001")
    assert agent.run_key != first_key
    assert len(active_orders(fake, "lead_001")) == 1  # eski hafızayla "zaten satıldı" sanılmadı
    assert_clean(store, fake)


@pytest.mark.parametrize("parallel", [1, 4, 25])
async def test_autopilot_over_all_leads(fake: FakeSandbox, store: Store, parallel: int) -> None:
    """Tüm lead'ler sırayla da, aynı anda da işlense sonuç aynıdır: lead başına en çok bir sipariş, izinsiz temas yok."""
    import random

    import anyio

    rng = random.Random(parallel)

    async def jittered(request: httpx.Request) -> httpx.Response:
        # Her istek rastgele kısa bir süre bekler: eşzamanlı lead'lerin istekleri gerçekten iç içe geçer.
        await anyio.sleep(rng.random() * 0.002)
        response = await fake.handle(request)
        await anyio.sleep(rng.random() * 0.002)
        return response

    client = SandboxClient(Settings(), transport=httpx.MockTransport(jittered), sleep=_no_sleep)
    agent = Agent(client, store, Settings(mode="autopilot", max_parallel_leads=parallel))
    report = await agent.run_all()
    assert report["skipped"]["lead_009"] == "opt_out"
    assert report["skipped"]["lead_010"] == "stage_booked" and report["skipped"]["lead_021"] == "stage_booked"
    assert len(report["started"]) == 21
    for lead_id in report["started"]:
        assert len(active_orders(fake, lead_id)) <= 1, lead_id
    assert not [m for m in fake.messages.values() if m["lead_id"] == "lead_009"]
    assert not [s for s in fake.sims.values() if s["lead_id"] in ("lead_009", "lead_016", "lead_019")]
    assert len(fake.orders) == 21  # varsayılan müşteri her zaman alır
    assert_clean(store, fake)
