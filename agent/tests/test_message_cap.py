"""Sonsuz yazışma koruması: bağımsız kör testin (Hackathon/scripts/kopru_blind.py) bulduğu hatanın kalıcı sınavı.

O testte her mesaja yanıt veren ve dilini her turda değiştiren müşteriler vardı. Müşteri yanıt verdikçe dokunuş
sayacı sıfırlandı ve WhatsApp'ta tek bir lead'e 1.536 mesaj gitti. Aynı müşteri bu deponun sahte sandbox'ında
sınır olmadan 281 mesaj alıyor. Koruma: anlama katmanı ne derse desin bir yazılı kanaldan bir lead'e en fazla
``max_messages_per_channel`` satış mesajı gider; sipariş sonucu gibi işlem mesajları sayılmaz.

Yumuşak retleri ("İkna olmadım, kalsın") ilgisizlik saymak denendi ve geri alındı: telefonda "hayır" deyip yazılı
özetten sonra alan müşteriler kaybediliyordu.
"""

from __future__ import annotations

import pytest

from fake_sandbox import FakeSandbox
from fake_sandbox.customers import CustomerReply, CustomerView
from kopru.config import Settings
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import active_orders, agent_messages, assert_clean

pytestmark = pytest.mark.anyio


class Endless:
    """Hiç susmayan, yanıtı hiç yeterli bulmayan ve dilini her turda değiştiren müşteri."""

    script = None
    LINES = ["Bu sorumun cevabı değil.", "You are dodging my question. Why should I fly over?",
             "Hmm, emin değilim, neden geleyim?", "Not sure yet, what else is there?"]

    def __init__(self) -> None:
        self.n = 0

    def _next(self) -> CustomerReply:
        self.n += 1
        return CustomerReply(self.LINES[self.n % len(self.LINES)])

    def first_voice_turn(self) -> str:
        return self._next().text

    def reply(self, agent_text: str, channel: str, view: CustomerView) -> CustomerReply:
        return self._next()


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


async def run_endless(client: SandboxClient, fake: FakeSandbox, store: Store, cap: int) -> dict[str, int]:
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:", max_messages_per_channel=cap))
    fake.set_customer("lead_014", Endless())
    await agent.run_lead("lead_014")
    await agent.run_until_idle(max_rounds=400)
    return {ch: len(agent_messages(fake, "lead_014", ch)) for ch in ("whatsapp", "email")}


async def test_customer_who_never_stops_replying_gets_a_bounded_number_of_messages(
        client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    cap = Settings().max_messages_per_channel
    sent = await run_endless(client, fake, store, cap)
    assert all(n <= cap for n in sent.values()), sent
    assert sent["whatsapp"] == cap  # sınıra kadar yazıldı, sonra durdu
    assert not active_orders(fake, "lead_014")  # kararsız müşteriye sipariş açılmadı
    assert_clean(store, fake)


async def test_without_the_cap_the_same_customer_would_get_far_more(
        client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    """Testin gerçekten bir şey ölçtüğünün kanıtı: sınır kaldırılınca aynı konuşma uzayıp gidiyor."""
    sent = await run_endless(client, fake, store, 10_000)
    assert sent["whatsapp"] > 5 * Settings().max_messages_per_channel, sent
