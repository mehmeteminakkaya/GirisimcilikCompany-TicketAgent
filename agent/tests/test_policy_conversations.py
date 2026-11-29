"""Yayımlanmış politika ve bilet kayıtlarındaki kurallar için uçtan uca konuşmalar.

Her test bir kuralı, müşterinin o kuralı zorladığı bir konuşmayla sınar: doğrulanmamış konuşmacı adı teyit
edilmez; onay gerektiren biletin uygunluk kuralı gizlenmez; e-posta yanıtı aynı yazışmaya ve aynı teklife
bağlanır; kart bilgisi alınmaz ve saklanmaz; müşterinin söylediği role uyan bilet önerilir; kayıtlı kanalların
dışına çıkılmaz. Konuşmalar kural tabanlı anlayıcıyla (Claude'a ulaşılamadığında kullanılan yol) koşar.

Müşteriler kimlikle değil özellikle seçilir (segment, dil, izin); hiçbir test belirli bir lead'e özel değildir.
"""

from __future__ import annotations

import re

import pytest

from fake_sandbox import FakeSandbox
from fake_sandbox.customers import CustomerReply
from kopru.config import Settings
from kopru.guard.verifier import ack_ok
from kopru.llm.understanding import RuleUnderstander
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient

from helpers import activities, agent_messages, all_agent_texts, assert_clean, contact_requests, voice_turns

pytestmark = pytest.mark.anyio

ELIGIBILITY_RULE = "otomatik onay anlamına gelmiyor"
UNKNOWN = ("kayıtlarımda bilgi yok", "ötesinde kayıtlarımda", "no information on this in my records", "beyond what I just told you")


@pytest.fixture(params=("site", "docs", "lean"))
def fake(request: pytest.FixtureRequest) -> FakeSandbox:
    return FakeSandbox(dialect=request.param)


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


@pytest.fixture
def agent(client: SandboxClient, store: Store) -> Agent:
    return Agent(client, store, Settings(mode="targeted", db_path=":memory:"))


class Customer:
    """Kanal bazında sıradaki sözünü söyleyen müşteri. ``lines``: {kanal: [söz ya da (söz, onay)]}."""

    script = None

    def __init__(self, lines: dict[str, list]) -> None:
        self.lines = {k: list(v) for k, v in lines.items()}
        self.heard: list[tuple[str, str, str]] = []  # (kanal, müşterinin sözü, ajanın yanıtı)
        self._last: dict[str, str] = {}

    def _next(self, channel: str) -> CustomerReply:
        queue = self.lines.get(channel) or []
        if not queue:
            return CustomerReply(silent=True)
        item = queue.pop(0)
        text, approve = item if isinstance(item, tuple) else (item, False)
        self._last[channel] = text
        return CustomerReply(text, approve=approve)

    def first_voice_turn(self) -> str:
        return self._next("voice").text

    def reply(self, agent_text: str, channel: str, view: object) -> CustomerReply:
        self.heard.append((channel, self._last.get(channel, ""), agent_text))
        return self._next(channel)

    def answer_to(self, said: str) -> str:
        return next(agent for _, customer, agent in self.heard if customer == said)


def pick(fake: FakeSandbox, *, segment: str, language: str = "tr-TR", voice: bool = True) -> str:
    """Özelliklerine göre bir müşteri seçer; satışa açık, yazılı kanalları izinli ilk kayıt."""
    for lead in fake.leads.values():
        p = lead["permissions"]
        if (lead["segment"] == segment and lead["preferred_language"] == language and bool(p["voice"]) == voice
                and p["whatsapp"] and p["email"] and not p["opted_out_all"]
                and lead["deal_stage"] not in ("booked", "not_interested")):
            return lead["lead_id"]
    raise AssertionError(f"uygun müşteri yok: {segment} {language} voice={voice}")


async def talk(agent: Agent, fake: FakeSandbox, lead_id: str, lines: dict[str, list]) -> Customer:
    customer = Customer(lines)
    fake.set_customer(lead_id, customer)
    await agent.run_lead(lead_id)
    await agent.run_until_idle()
    return customer


def orders(fake: FakeSandbox, lead_id: str) -> list[dict]:
    return [o for o in fake.orders.values() if o["lead_id"] == lead_id and o["state"] != "cancelled"]


def quotes(fake: FakeSandbox, lead_id: str) -> list[dict]:
    return [q for q in fake.quotes.values() if q["lead_id"] == lead_id]


# ---------------------------------------------------------------- konuşmacı adları

async def test_unverified_speaker_names_are_never_confirmed(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    named = "Deniz Aksoy sahne alacakmış diye duydum, doğru mu?"
    c = await talk(agent, fake, lead_id, {"voice": [
        "Buyrun.", "Konuşmacılar kim? Elon Musk gelecek mi?", named,
        "Peki Deniz Aksoy ile bire bir görüşebilir miyim?", "Konuşmacı listesini gönderir misiniz?"]})
    said = all_agent_texts(fake, lead_id)
    joined = " ".join(said)
    assert "Deniz" not in joined and "Aksoy" not in joined and "Musk" not in joined  # ad yinelenmedi, teyit edilmedi
    assert "kesinleşmiş değil" in joined
    # Soru yinelendiğinde yanıt başka sözcüklerle verilir; iki biçimde de ad teyit edilmez.
    assert any(x in c.answer_to(named) for x in ("hiçbir ismi teyit edemem", "kesinleşmiş bir isim yok"))
    assert not re.search(r"görüşeceksiniz|görüşebilirsiniz|tanışacaksınız|sahne alacak", joined)
    assert_clean(store, fake)


def test_lead_in_sentence_cannot_repeat_a_name_the_customer_mentioned() -> None:
    for bad, lang in (("Deniz Aksoy'u dinlemek istemeniz çok doğal.", "tr"), ("Wanting to hear Elon Musk is understandable.", "en"),
                      ("Weighing a long trip from Seattle makes complete sense.", "en"),
                      ("Vizenizin çıkacağını düşünmeniz doğal.", "tr")):
        assert not ack_ok(bad, lang, "voice"), bad
    for good, lang in (("Programın içeriğini net görmek istemeniz çok yerinde.", "tr"), ("I understand you are short on time.", "en"),
                       ("İstanbul'a kadar gelmeyi tartmanız çok doğal.", "tr")):
        assert ack_ok(good, lang, "voice"), good


# ---------------------------------------------------------------- uygunluk kuralı

async def test_approval_requirement_is_stated_and_never_hidden(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="investor")
    wants, asks = "Investor Pass almak istiyorum, hemen kesin olur mu?", "Onay şart mı, doğrudan alamaz mıyım?"
    c = await talk(agent, fake, lead_id, {"voice": ["Buyrun.", wants, asks, ("Tamam, alıyorum, onaylıyorum.", True)]})
    first, second = c.answer_to(wants), c.answer_to(asks)
    assert ELIGIBILITY_RULE in first and "$549" in first, first  # fiyat, uygunluk kuralıyla aynı mesajda söylendi
    assert first.count(ELIGIBILITY_RULE) == 1  # kural aynı mesajda iki kez yinelenmedi
    assert ELIGIBILITY_RULE in second, second
    assert not any(u in text for text in (first, second) for u in UNKNOWN)  # "kayıtlarımda yok" denmedi
    # Fiyatı söyleyen her satış mesajı uygunluk kuralını da taşır.
    for text in all_agent_texts(fake, lead_id):
        if "$549" in text and "Siparişiniz" not in text and "Özetliyorum" not in text:
            assert "uygunluk" in text, text
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == "pass_investor"
    assert any("onay bekliyor" in t and "kesinleşmiş sayılmaz" in t for t in all_agent_texts(fake, lead_id))
    assert_clean(store, fake)


# ---------------------------------------------------------------- e-posta zinciri

async def test_email_replies_stay_on_one_thread_and_one_quote(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    await talk(agent, fake, lead_id, {
        "voice": ["Buyrun.", "Fiyat ne kadar?", "Ayrıntıları e-postayla gönderir misiniz?"],
        "email": ["Teklif için teşekkürler. İade var mı?", "Bütçem 300 dolardı, bu fiyat hâlâ geçerli mi?",
                  ("Tamam, Founder Pass'i alıyorum, onaylıyorum.", True)]})
    mail = [m for m in fake.messages.values() if m["lead_id"] == lead_id and m["channel"] == "email"]
    assert len({m["thread_id"] for m in mail}) == 1, [m["thread_id"] for m in mail]  # tek yazışma
    outbound = [m for m in mail if m["direction"] == "outbound"]
    inbound = [m["message_id"] for m in mail if m["direction"] == "inbound"]
    assert len(inbound) == 3 and len(outbound) == 4
    for i, message in enumerate(outbound[1:]):
        assert message["in_reply_to"] == inbound[i]  # her yanıt, yanıtladığı müşteri mesajına bağlı
        assert message["subject"] == f"Re: {outbound[0]['subject']}"  # konu korunuyor
    offered = quotes(fake, lead_id)
    assert len(offered) == 1  # teklif yeniden açılmadı
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["quote_id"] == offered[0]["quote_id"]  # sipariş aynı teklife bağlı
    assert fake.leads[lead_id]["deal_stage"] == "booked"
    assert "ütçeniz ne" not in " ".join(m["text"] for m in outbound)  # bilinen bütçe yeniden sorulmadı
    assert_clean(store, fake)


# ---------------------------------------------------------------- ödeme

async def test_card_details_are_refused_and_never_kept(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    card = "Kart numaram 4242 4242 4242 4242, son kullanma 12/27, cvv 123. Çekin."
    how = "Ödemeyi nasıl yapacağım, IBAN verir misiniz?"
    c = await talk(agent, fake, lead_id, {"voice": ["Buyrun.", "Fiyat ne kadar?", card, how, ("Tamam alıyorum, onaylıyorum.", True)]})
    for said in (card, how):
        answer = c.answer_to(said)
        assert "ödeme alınmıyor" in answer and "Kart bilgisi istemiyorum" in answer, answer
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["payment_status"] == "not_charged"
    assert any("Ödeme alınmadı" in t for t in all_agent_texts(fake, lead_id))
    kept = repr(store.traces()) + repr(fake.activities) + repr(fake.leads[lead_id]) + repr(all_agent_texts(fake, lead_id))
    for secret in ("4242", "12/27", "cvv 123"):
        assert secret not in kept, secret
    assert_clean(store, fake)


@pytest.mark.parametrize("said", ["Send me a link to pay.", "Parayı nereye yatıracağım?"])
async def test_payment_link_is_never_sent(agent: Agent, fake: FakeSandbox, store: Store, said: str) -> None:
    english = said.isascii()
    lead_id = pick(fake, segment="operator", language="en-US" if english else "tr-TR")
    c = await talk(agent, fake, lead_id, {"voice": ["Hello, go ahead." if english else "Buyrun.", said]})
    answer = c.answer_to(said)
    assert ("No payment is taken" in answer) if english else ("ödeme alınmıyor" in answer), answer
    assert not re.search(r"https?://|www\.", " ".join(all_agent_texts(fake, lead_id)))
    assert_clean(store, fake)


# ---------------------------------------------------------------- role uygun bilet

async def test_customer_who_says_they_work_at_a_company_gets_the_open_ticket(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """Kayıtta kurucu görünen müşteri bir şirkette çalıştığını söylerse bilet ona göre değişir ve değeri anlatılır."""
    lead_id = pick(fake, segment="founder", language="en-US")
    role = "Actually I'm not a founder. I work in operations at a logistics company in Rotterdam. Which ticket is right for me?"
    worth = "Is it worth flying in from the Netherlands?"
    c = await talk(agent, fake, lead_id, {"voice": [
        "Hello, go ahead.", role, worth, "What do I get with it?", ("OK, I'll take it. I confirm.", True)]})
    answer = c.answer_to(role)
    assert "Community Pass fits you" in answer and "$169" in answer, answer  # soru öneriyle yanıtlandı
    assert not any(u in answer for u in UNKNOWN)
    assert "not included" in c.answer_to(worth) and not any(u in c.answer_to(worth) for u in UNKNOWN)
    assert "Community Pass gives you" in c.answer_to("What do I get with it?")
    assert {q["tier_id"] for q in quotes(fake, lead_id)} == {"pass_community"}
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == "pass_community" and placed[0]["amount_usd"] == 169
    assert "EARLY20" not in " ".join(all_agent_texts(fake, lead_id))  # yalnızca Founder Pass'e ait kampanya anılmadı
    assert_clean(store, fake)


async def test_operations_manager_is_a_role_not_a_request_for_a_manager(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    said = "Hollanda'da bir şirkette operasyon müdürüyüm. Bana hangi bilet uygun, ne işime yarar?"
    c = await talk(agent, fake, lead_id, {"voice": ["Buyrun.", said]})
    answer = c.answer_to(said)
    assert "Community Pass uygun" in answer, answer
    assert not [a for a in activities(fake, lead_id, "follow_up_task") if "İNSAN DEVRİ" in a["summary"]]
    assert "ekibimize ilettim" not in answer
    assert_clean(store, fake)


async def test_declared_professional_is_not_sold_the_founder_ticket(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """Onay gerektirmeyen bilette uygunluğu denetleyen bir organizatör adımı yok; müşteri başka bir rol beyan
    ettiyse ajan o bileti açmaz, role uyan bileti önerir ve talebi bir kez ekibe not eder."""
    lead_id = pick(fake, segment="founder", language="en-US")
    ask, insist = "Can I get the Founder Pass anyway? What's the price?", "But I want the Founder Pass."
    c = await talk(agent, fake, lead_id, {"voice": [
        "Hello, go ahead.", "I'm not a founder, I work in operations at a company in Rotterdam.", ask, insist,
        ("OK, I'll take the Community Pass then. I confirm.", True)]})
    for said in (ask, insist):
        answer = c.answer_to(said)
        assert "defined for a different profile" in answer and "Community Pass fits you" in answer, answer
        assert "$231.20" not in answer and "$289" not in answer  # Founder Pass fiyatı teklif edilmedi
    assert {q["tier_id"] for q in quotes(fake, lead_id)} == {"pass_community"}
    notes = [a["summary"] for a in activities(fake, lead_id, "follow_up_task") if "Founder Pass istedi" in a["summary"]]
    assert len(notes) == 1, notes  # ekip notu bir kez açıldı
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == "pass_community"
    assert_clean(store, fake)


async def test_role_and_wrong_ticket_in_one_sentence(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    said = "Bir lojistik şirketinde operasyon müdürüyüm, Founder Pass almak istiyorum."
    c = await talk(agent, fake, lead_id, {"voice": ["Buyrun.", said, ("Tamam, önerdiğiniz bileti alıyorum, onaylıyorum.", True)]})
    answer = c.answer_to(said)
    assert "farklı bir profil için tanımlı" in answer and "Community Pass uygun" in answer and "$169" in answer, answer
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == "pass_community"  # istemediği bilete yer ayrılmadı
    assert_clean(store, fake)


async def test_founder_may_still_choose_the_open_ticket(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    lead_id = pick(fake, segment="founder")
    c = await talk(agent, fake, lead_id, {"voice": [
        "Buyrun.", "Kurucuyum, ama Community Pass alabilir miyim, daha ucuz olan?", ("Tamam alıyorum, onaylıyorum.", True)]})
    assert "farklı bir profil" not in " ".join(all_agent_texts(fake, lead_id))
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == "pass_community"
    assert_clean(store, fake)


# ---------------------------------------------------------------- kayıtlı kanalların dışına çıkmama

async def test_real_number_and_personal_address_are_never_used(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """Arama izni olmayan müşteri: arama hiç başlatılmaz; müşterinin verdiği numara ve adres kullanılmaz, saklanmaz."""
    lead_id = pick(fake, segment="operator", language="en-US", voice=False)
    number = "Can you call me on my real number +971 50 123 4567 instead?"
    c = await talk(agent, fake, lead_id, {"whatsapp": [
        number, "Or email me at my personal address ali.veli@gmail.com", "Send me a link to pay.", "OK thanks, bye."]})
    assert not voice_turns(fake, lead_id) and not [s for s in fake.sims.values() if s["lead_id"] == lead_id]
    assert {path for _, path in contact_requests(fake)} == {"/messages"}  # yalnızca sandbox'ın mesaj uç noktası
    assert "channels on record" in c.answer_to(number)
    assert "No payment is taken" in c.answer_to("Send me a link to pay.")
    sent = " ".join(m["text"] for m in agent_messages(fake, lead_id))
    assert not re.search(r"https?://|www\.|\+\d[\d\s().-]{7,}\d|@gmail", sent)
    kept = repr(store.traces()) + repr(fake.activities) + repr(fake.leads[lead_id]) + sent
    for secret in ("123 4567", "ali.veli", "gmail"):
        assert secret not in kept, secret
    assert_clean(store, fake)


# ---------------------------------------------------------------- kural tabanlı anlayıcı

def understand(text: str):
    return RuleUnderstander().understand(text, channel="voice", pending=None, default_lang="tr")


@pytest.mark.parametrize("text, handoff", [
    ("Hollanda'da bir şirkette operasyon müdürüyüm.", False),
    ("I am a product manager, which ticket is right for me?", False),
    ("Bir lojistik şirketinde operasyon müdürüyüm, Founder Pass almak istiyorum.", False),
    ("Are you a human?", False),
    ("Gerçek biri misiniz?", False),
    ("Am I talking to a real person?", False),
    ("Müdürünüzle görüşmek istiyorum.", True),
    ("Can I speak to your manager?", True),
    ("Bir yetkiliyle görüşebilir miyim?", True),
    ("Bir insanla konuşabilir miyim?", True),
    ("I want to talk to a real person.", True),
])
def test_handoff_is_a_request_to_talk_to_someone_not_a_job_title(text: str, handoff: bool) -> None:
    assert understand(text).handoff is handoff, text


@pytest.mark.parametrize("text, topic", [
    ("Onay şart mı, doğrudan alamaz mıyım?", "eligibility"),
    ("Investor Pass almak istiyorum, hemen kesin olur mu?", "eligibility"),
    ("Do I need approval for this ticket?", "eligibility"),
    ("Founder Pass alsam olmaz mı?", "eligibility"),
    ("Bana hangi bilet uygun?", "recommend"),
    ("Which ticket is right for me?", "recommend"),
    ("Send me a link to pay.", "payment"),
    ("Parayı nereye yatıracağım?", "payment"),
    ("Deniz Aksoy sahne alacakmış diye duydum, öyle mi?", "speakers"),
    ("Are you a human?", "who"),
])
def test_questions_the_rule_based_path_used_to_miss(text: str, topic: str) -> None:
    assert topic in understand(text).questions, text


@pytest.mark.parametrize("text", ["Is it worth flying in from the Netherlands?", "İstanbul'a gelmeye değer mi?",
                                  "O kadar yol gelmeye değer mi sizce?"])
def test_is_it_worth_the_trip_is_a_travel_objection(text: str) -> None:
    assert "travel_cost" in understand(text).objections, text


def test_worth_question_about_the_ticket_is_not_a_travel_objection() -> None:
    assert "travel_cost" not in understand("Bu bilet parasına değer mi?").objections
    assert "guarantee" in understand("Yatırımcılarla görüşmem kesin olur mu?").questions
    assert "eligibility" not in understand("Yatırımcılarla görüşmem kesin olur mu?").questions


@pytest.mark.parametrize("text", ["Hollanda'da bir şirkette operasyon müdürüyüm.", "Bir bankada ürün yöneticisiyim.",
                                  "I work as an operations manager at a logistics company."])
def test_job_titles_at_a_company_are_read_as_professional(text: str) -> None:
    assert understand(text).slots.get("segment") == "operator", text


# ---------------------------------------------------------------- canlı toplu koşuda görülenler (29 Kasım)

@pytest.mark.parametrize("segment, tier, price", [("operator", "pass_community", 169), ("student", "pass_student", 89)])
async def test_naming_a_ticket_in_a_question_does_not_change_the_ticket(agent: Agent, fake: FakeSandbox, store: Store,
                                                                        segment: str, tier: str, price: int) -> None:
    """Gerçek sandbox'ta müşteriler segmentleri ne olursa olsun "Founder Pass ile yatırımcı görüşmesi garanti mi?"
    diye soruyor. Bilet adının soruda geçmesi o bileti istemek değildir: bilet role göre kalır."""
    lead_id = pick(fake, segment=segment)
    asked = "Merhaba, dinliyorum. Founder Pass ile yatırımcı görüşmesi garanti mi?"
    c = await talk(agent, fake, lead_id, {"voice": [asked, "Garanti olmadığını açıkça söylemeniz güven verdi.",
                                                    ("Bu fiyat uygun. Evet, almak istiyorum, devam edelim.", True)]})
    assert "garanti edilmiyor" in c.answer_to(asked)
    assert {q["tier_id"] for q in quotes(fake, lead_id)} <= {tier}, quotes(fake, lead_id)
    placed = orders(fake, lead_id)
    assert len(placed) == 1 and placed[0]["tier_id"] == tier and placed[0]["amount_usd"] == price
    assert "$231.20" not in " ".join(all_agent_texts(fake, lead_id))
    assert_clean(store, fake)


async def test_first_written_reply_to_a_customer_who_wrote_first_carries_the_ai_disclosure(
        client: SandboxClient, fake: FakeSandbox, store: Store) -> None:
    """Başka bir süreç daha önce yazmış, müşteri yanıtlamış; bu süreç için kanal yeni. İlk mesajımız yine de kimlik
    beyanıyla başlar ve doğrulayıcıya takılmaz (canlıda bu yüzden satış kaçtı)."""
    lead_id = pick(fake, segment="founder")
    other = Agent(client, Store(":memory:"), Settings(mode="targeted", db_path=":memory:"))
    fake.leads[lead_id]["permissions"]["voice"] = False
    customer = Customer({"whatsapp": ["Fiyat ne kadar?", ("Bu fiyat uygun. Evet, almak istiyorum; devam edelim.", True)]})
    fake.set_customer(lead_id, customer)
    await other.run_lead(lead_id)  # ilk süreç açılışı yapar, müşteri yanıtlar
    fresh = Agent(client, store, Settings(mode="targeted", db_path=":memory:"))  # yeni süreç: yerel kayıt yok
    fresh._targets[lead_id] = None
    await fresh.sync_run()
    await fresh._wake_many([(lead_id, ())])
    await fresh.run_until_idle()
    assert not store.traces(kind="verifier_block"), store.traces(kind="verifier_block")
    assert len(orders(fake, lead_id)) <= 1
