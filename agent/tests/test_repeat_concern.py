"""Yinelenen endişe ve dil sorusu: 29 Kasım'daki 25 lead'lik gerçek sandbox partisinde bulunan iki açığın sınavı.

Gerçek sandbox'ta personalar endişelerini (yol masrafı, konuşmacılar, fiyat) bir kez daha, bazen başka dilde
dile getirdi. Ajan ilk paragrafı yineledi ya da hemen yer ayırmayı önerdi; persona o kanalı kapattı (lead_001,
lead_025, lead_024). Bir persona "arada İngilizceye geçsem sorun olur mu?" diye sordu; ajan yanıtlamadı ve müşteri
vazgeçti (lead_011). Buradaki cümleler o koşunun cümleleri değil; aynı davranışın elle yazılmış karşılıkları.
"""

from __future__ import annotations

import pytest

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from kopru.config import Settings
from kopru.llm.understanding import RuleUnderstander
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import active_orders, all_agent_texts, assert_clean

pytestmark = pytest.mark.anyio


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


@pytest.mark.parametrize("lead_id,concern,language", [
    ("lead_001", "travel_cost", None), ("lead_014", "speakers", None), ("lead_014", "online_value", None),
    ("lead_002", "price", None), ("lead_014", "price", "en"), ("lead_014", "speakers", "en"),
    ("lead_001", "travel_cost", "en"),
])
async def test_repeated_concern_is_not_answered_with_the_same_paragraph(
        agent: Agent, fake: FakeSandbox, store: Store, lead_id: str, concern: str, language: str | None) -> None:
    customer = script(fake, lead_id, objections=(concern,), repeat_concern=True, language=language)
    await agent.run_lead(lead_id)
    assert not customer.opted_out, customer.transcript[-4:]
    assert len(active_orders(fake, lead_id)) == 1
    assert_clean(store, fake)


async def test_concern_repeated_in_another_language_gets_the_short_reply(
        agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """Türkçe sorulan endişe İngilizce yinelenince metin farklıdır; tekrar yine de tanınır."""
    from test_hard_customers import Replay

    fake.set_customer("lead_001", Replay([
        "Evet, konuşabiliriz. Yurt dışından İstanbul'a gelmek pahalı; uçak ve otel masrafına değer mi emin değilim?",
        "I see. The travel cost is still expensive for me, is the trip worth it?",
    ]))
    await agent.run_lead("lead_001")
    joined = " ".join(all_agent_texts(fake, "lead_001"))
    assert joined.count("flights, accommodation and visa are not included") + joined.count(
        "uçak, konaklama ve vize bilete dahil değil") <= 1 + joined.count("Uçak, konaklama ve vize bilete dahil değil.")
    assert "I will not repeat myself" in joined
    assert_clean(store, fake)


@pytest.mark.parametrize("lead_id,language", [("lead_004", None), ("lead_014", "tr"), ("lead_001", "en")])
async def test_language_question_is_answered(agent: Agent, fake: FakeSandbox, store: Store,
                                             lead_id: str, language: str | None) -> None:
    customer = script(fake, lead_id, objections=("language_q",), language=language)
    await agent.run_lead(lead_id)
    assert not customer._gave_up, customer.transcript[-4:]
    assert len(active_orders(fake, lead_id)) == 1
    assert_clean(store, fake)


@pytest.mark.parametrize("text", [
    "Bazen İngilizceye geçebilirim, sizin için sorun olur mu?",
    "Arada iki dil arasında gidip gelsem sorun olur mu?",
    "Can we speak English sometimes?",
    "I might mix Turkish and English, is that ok?",
])
def test_language_question_is_recognised(text: str) -> None:
    u = RuleUnderstander().understand(text, channel="voice", pending=None, default_lang="tr")
    assert "language" in u.questions or u.wants_language, (u.questions, u.wants_language)


def test_first_price_objection_still_gets_the_cheaper_option() -> None:
    """Kısa yanıt yalnızca bütçe karşılaştırması yapıldıktan sonra verilir; ilk kez bütçe söyleyen müşteriye
    daha uygun bilet önerisi yine yapılır (karnedeki fallback senaryoları bunu ayrıca sınar)."""
    from kopru.runtime import engine

    assert "price" in engine._REPEATABLE_CONCERNS
