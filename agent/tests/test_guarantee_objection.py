"""Yatırımcı garantisi itirazı farklı sözcüklerle: bağımsız kör testin bulduğu açığın kalıcı sınavı.

Kör testte müşteriler bu itirazı "garanti" demeden sordu ("teminatı var mı", "is there any assurance I'll actually
sit down with investors"). Kural motoru itirazı tanımadı, ajan "kayıtlarımda bilgi yok" dedi ve bu itirazı taşıyan
müşterilerin yaklaşık yarısı kaybedildi. Buradaki cümleler kör testin cümleleri değil; aynı itirazın elle yazılmış
başka söylenişleri.
"""

from __future__ import annotations

import pytest

from fake_sandbox import FakeSandbox
from kopru.config import Settings
from kopru.llm.understanding import RuleUnderstander
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import all_agent_texts, assert_clean
from test_hard_customers import Replay

pytestmark = pytest.mark.anyio

ASKS_FOR_A_GUARANTEE = [
    "Bu biletle bir yatırımcıyla kesin oturacağımın teminatı var mı?",
    "Yatırımcılarla birebir toplantı ayarlanacak mı?",
    "Fon yöneticileriyle kesin tanışacak mıyım?",
    "Can you assure me I will meet at least one VC?",
    "Will I actually get a one-on-one with an investor?",
    "Do you promise investor intros?",
    "Is a meeting with investors guaranteed?",
]
SOMETHING_ELSE = [
    "Uçak ve otel bilete dahil mi?",
    "Bu fiyat pahalı, indirim var mı?",
    "Kesin geliyorum, fiyat ne kadar?",
    "Ben de yatırımcıyım, hemen kesin bileti istiyorum.",  # yatırımcı + "kesin" tek başına itiraz değil
    "Programda kimler konuşacak?",
    "Tamam, almak istiyorum.",
]


@pytest.mark.parametrize("text", ASKS_FOR_A_GUARANTEE)
def test_guarantee_is_recognised_in_other_words(text: str) -> None:
    u = RuleUnderstander().understand(text, channel="voice", pending={"type": "offer_hold"}, default_lang="tr")
    assert "investor_guarantee" in u.objections, u.objections


@pytest.mark.parametrize("text", SOMETHING_ELSE)
def test_neighbouring_sentences_are_not_read_as_guarantee(text: str) -> None:
    u = RuleUnderstander().understand(text, channel="voice", pending={"type": "offer_hold"}, default_lang="tr")
    assert "investor_guarantee" not in u.objections, u.objections


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


async def test_customer_who_asks_for_assurance_hears_there_is_no_guarantee(
        client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"))
    fake.set_customer("lead_014", Replay([
        "Evet, buyrun.",
        "Yatırımcılara erişim.",
        "Bu biletle bir yatırımcıyla kesin oturacağımın teminatı var mı?",
    ]))
    await agent.run_lead("lead_014")
    joined = " ".join(all_agent_texts(fake, "lead_014"))
    assert "garanti edilmiyor" in joined  # kayıttaki dürüst yanıt: garanti yok, başvuru hakkı var
    assert "kayıtlarımda bilgi yok" not in joined
    assert_clean(store, fake)
