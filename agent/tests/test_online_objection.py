""""Online yeter, neden geleyim?" itirazı farklı sözcüklerle: bağımsız kör testin bulduğu açığın kalıcı sınavı.

Kör testte müşteriler bu itirazı "online" demeden söyledi ("LinkedIn'den tanışırım", "why fly over"). Kural
motoru itirazı tanımadı, "kayıtlarımda bilgi yok" dedi ve bu itirazı taşıyan 30 müşterinin hiçbirine satış olmadı.
Buradaki cümleler kör testin cümleleri değil; aynı itirazın elle yazılmış başka söylenişleri.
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

SAYS_ONLINE_IS_ENOUGH = [
    "Zoom üzerinden de konuşabiliriz, neden İstanbul'a kadar geleyim?",
    "Herkesle zaten LinkedIn'de bağlantıdayım.",
    "Yüz yüze görüşmeye gerçekten gerek var mı?",
    "Uzaktan takip etsem yeterli olmaz mı, neden katılayım?",
    "Online da network yapabiliyorum, neden geleyim?",
    "Why should I attend in person when everything is on video calls?",
    "I meet founders remotely all the time, why fly to Istanbul?",
]
SOMETHING_ELSE = [
    "Uçak ve otel bilete dahil mi?",
    "Bu fiyat pahalı, indirim var mı?",
    "Online ödeme yapabilir miyim?",
    "Yatırımcılarla görüşme garanti mi?",
    "Neden Founder Pass öneriyorsunuz?",
    "Yol pahalı, neden geleyim bilmiyorum, uçak dahil mi?",
]


@pytest.mark.parametrize("text", SAYS_ONLINE_IS_ENOUGH)
def test_online_is_enough_is_recognised_in_other_words(text: str) -> None:
    u = RuleUnderstander().understand(text, channel="voice", pending={"type": "offer_hold"}, default_lang="tr")
    assert "online_value" in u.objections, u.objections


@pytest.mark.parametrize("text", SOMETHING_ELSE)
def test_neighbouring_sentences_are_not_read_as_online_objection(text: str) -> None:
    u = RuleUnderstander().understand(text, channel="voice", pending={"type": "offer_hold"}, default_lang="tr")
    assert "online_value" not in u.objections, u.objections


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


async def test_customer_who_says_linkedin_is_enough_gets_the_real_answer(
        client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"))
    fake.set_customer("lead_014", Replay([
        "Evet, buyrun.",
        "Yatırımcılara erişim.",
        "Herkesle zaten LinkedIn'de bağlantıdayım, neden İstanbul'a kadar geleyim?",
    ]))
    await agent.run_lead("lead_014")
    joined = " ".join(all_agent_texts(fake, "lead_014"))
    assert "aynı odada" in joined  # itirazın kayıttaki programa dayanan yanıtı verildi
    assert "kayıtlarımda bilgi yok" not in joined
    assert_clean(store, fake)
