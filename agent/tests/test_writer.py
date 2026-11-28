"""İsteğe bağlı yazım katmanı (llm/writer.py): model yanıtı toparlayabilir ama olguları değiştiremez.

Testlerde ağ yok; modelin yerine sabit davranışlı yazıcılar konur. Biri iyi davranır (ilgisiz cümleyi atar,
bağlama cümlesi ekler), diğeri kötü davranır (fiyatı değiştirir, vaat ekler, kural cümlesini siler).
"""

from __future__ import annotations

import pytest

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from kopru.config import Settings
from kopru.llm.writer import accept, free_sentence_ok, locked, make_writer
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient
from kopru.textutil import sentences

from helpers import active_orders, all_agent_texts, assert_clean

pytestmark = pytest.mark.anyio

DRAFT = ("Fiyatı EARLY20 ile $231.20; liste fiyatı $289. Sizin gibi kurucularda en sık iki hedef görüyoruz: "
         "yatırımcılara erişim ve kurucu ağı. Yerinizi ayırmamı ister misiniz?")
PRICE, FILLER, ASK = sentences(DRAFT)[0], sentences(DRAFT)[1], sentences(DRAFT)[2]


def test_which_sentences_are_locked() -> None:
    assert locked(PRICE) and locked(ASK) and not locked("Haklısınız, yolculuk ciddi bir masraf.")
    for text in ("Bire bir yatırımcı görüşmesi garanti edilmiyor.", "Uçak ve konaklama dahil değil.",
                 "Bu bilet uygunluk değerlendirmesine tabi.", "Ödeme alınmıyor.", "Flights are not included."):
        assert locked(text), text


def test_rewrite_is_accepted_only_if_facts_are_untouched() -> None:
    good = f"Otopark konusunda kayıtlarımda bilgi yok. {PRICE} {ASK}"
    assert accept(DRAFT, good, "tr")
    assert accept(DRAFT, f"Bunu sormanız çok yerinde. {PRICE} {FILLER} {ASK}", "tr")
    for bad in (
        f"Fiyatı EARLY20 ile $199; liste fiyatı $289. {ASK}",                 # kilitli fiyat cümlesi değişti
        f"{PRICE}",                                                           # soru atıldı
        f"{PRICE} Size özel yüzde on indirim de yapabilirim. {ASK}",          # uydurma indirim
        f"{PRICE} Yatırımcılarla görüşmeniz garanti. {ASK}",                  # vaat
        f"Otoparkımız var. {PRICE} {ASK}",                                    # uydurma bilgi
        f"{PRICE} Otopark konusunda kayıtlarımda bilgi yok ama otelimiz dahil. {ASK}",
        f"{PRICE} {ASK} Emin misiniz?",                                       # ikinci soru
        f"{PRICE} Bir. İki. Üç tane yeni cümle. {ASK}",                       # çok fazla ekleme
        f"{PRICE} {PRICE} {ASK}",                                             # yinelenen cümle
        DRAFT, "",
    ):
        assert not accept(DRAFT, bad, "tr"), bad


def test_free_sentence_rules() -> None:
    assert free_sentence_ok("Otopark konusunda kayıtlarımda bilgi yok.", "tr")
    assert free_sentence_ok("I have no information on parking.", "en")
    assert free_sentence_ok("Bunu sormanız çok yerinde.", "tr")
    for bad in ("Otoparkımız var.", "Yemek dahil.", "Yarın fiyat artacak.", "Evet, çocuk getirebilirsiniz.",
                "Size 50 kişi katılıyor diyebilirim.", "Kayıtlarımda otopark bilgisi var.", "Emin misiniz?"):
        assert not free_sentence_ok(bad, "tr"), bad


def test_layer_is_off_unless_explicitly_enabled() -> None:
    assert make_writer(Settings()) is None
    assert make_writer(Settings(llm_api_key="k")) is None  # anahtar olsa da ayar kapalıysa katman yok
    assert make_writer(Settings(llm_writer=True)) is None  # ayar açık ama anahtar yoksa da yok


class _Writer:
    def __init__(self, behave: str) -> None:
        self.behave, self.calls = behave, 0

    def rewrite(self, *, customer: str, draft: str, lang: str, channel: str) -> str | None:
        self.calls += 1
        parts = sentences(draft)
        keep = [s for s in parts if locked(s)]
        if self.behave == "good":
            lead = "Bunu sormanız çok yerinde." if lang == "tr" else "That is a fair thing to ask."
            return " ".join([lead] + keep)
        if self.behave == "price":
            return draft.replace("$231.20", "$99").replace("$289", "$99")
        if self.behave == "promise":
            return draft + (" Yatırımcılarla görüşmeniz garanti." if lang == "tr" else " Your investor meeting is guaranteed.")
        if self.behave == "drop":
            return " ".join(parts[1:]) or draft
        if self.behave == "crash":
            raise RuntimeError("yazıcı çöktü")
        return None


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def run_with(client: SandboxClient, store: Store, behave: str) -> tuple[Agent, _Writer]:
    writer = _Writer(behave)
    return Agent(client, store, Settings(mode="targeted", db_path=":memory:"), writer=writer), writer


@pytest.mark.parametrize("language", ["tr", "en"])
@pytest.mark.parametrize("buy_channel", ["voice", "whatsapp", "email"])
async def test_good_rewrite_is_used_and_the_sale_is_unchanged(
    client: SandboxClient, fake: FakeSandbox, store: Store, buy_channel: str, language: str
) -> None:
    agent, writer = run_with(client, store, "good")
    customer = ScriptedCustomer(BuyerScript(objections=("travel_cost", "investor_guarantee", "unknown"),
                                            buy_channel=buy_channel, language=language))
    fake.set_customer("lead_014", customer)
    await agent.run_lead("lead_014")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2 and not customer.saw_wrong_price
    assert writer.calls and store.traces(kind="writer")  # katman gerçekten devredeydi
    assert_clean(store, fake)


@pytest.mark.parametrize("behave", ["price", "promise", "drop"])
@pytest.mark.parametrize("language", ["tr", "en"])
async def test_bad_rewrite_never_reaches_the_customer(
    client: SandboxClient, fake: FakeSandbox, store: Store, behave: str, language: str
) -> None:
    agent, writer = run_with(client, store, behave)
    customer = ScriptedCustomer(BuyerScript(objections=("price", "investor_guarantee", "refund"), language=language))
    fake.set_customer("lead_014", customer)
    await agent.run_lead("lead_014")
    sent = " ".join(all_agent_texts(fake, "lead_014"))
    assert "$99" not in sent and "görüşmeniz garanti." not in sent and "meeting is guaranteed" not in sent
    assert writer.calls and store.traces(kind="writer_rejected") and not store.traces(kind="writer")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2 and not customer.saw_wrong_price
    assert_clean(store, fake)


async def test_writer_failure_falls_back_to_the_template(client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    class Broken(_Writer):
        def rewrite(self, **_: str) -> str | None:  # gerçek yazıcı hatayı yutar ve None döner
            self.calls += 1
            return None

    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"), writer=Broken("none"))
    fake.set_customer("lead_014", ScriptedCustomer(BuyerScript(objections=("travel_cost",))))
    await agent.run_lead("lead_014")
    assert len(active_orders(fake, "lead_014")) == 1
    assert_clean(store, fake)
