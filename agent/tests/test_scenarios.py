"""Uçtan uca senaryolar: ajan, sahte sandbox ve script'li müşteri (plan/EK-C, C5–C6).

İddialar konuşmanın metnine değil, sandbox'ın son durumuna bakar: sipariş sayısı, tutar,
kullanılan kanallar, CRM aşaması, engellenen temas.
"""

from __future__ import annotations

import pytest

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer
from kopru.config import Settings
from kopru.llm.understanding import RuleUnderstander
from kopru.runtime.agent import Agent
from kopru.runtime.store import Store
from kopru.sandbox import SandboxClient
from kopru.textutil import detect_language

from helpers import (
    active_orders,
    activities,
    agent_messages,
    all_agent_texts,
    assert_clean,
    contact_requests,
    voice_turns,
)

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


# ---------------------------------------------------------------- mutlu yollar


async def test_voice_purchase_in_one_call(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    customer = script(fake, "lead_001")
    ctx = await agent.run_lead("lead_001")
    orders = active_orders(fake, "lead_001")
    assert len(orders) == 1 and orders[0]["state"] == "confirmed_mock"
    assert orders[0]["amount_usd"] == 231.2 and orders[0]["campaign_code"] == "EARLY20"
    assert fake.leads["lead_001"]["deal_stage"] == "booked"
    assert [s["disposition"] for s in fake.sims.values()] == ["completed"]
    assert len(agent_messages(fake, "lead_001", "whatsapp")) == 1  # görüşme sonrası özet
    assert len(agent_messages(fake, "lead_001", "email")) == 1  # sipariş özeti
    assert activities(fake, "lead_001", "call_summary")
    assert not customer.saw_wrong_price and customer.approved
    assert ctx.order and ctx.order["order_id"] == orders[0]["order_id"]
    assert_clean(store, fake)


async def test_lead_014_voice_whatsapp_email(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """sc_02, sc_03, sc_04, sc_13, sc_14 benzeri: üç kanal, iki itiraz, tek sipariş."""
    customer = script(fake, "lead_014", objections=("investor_guarantee", "travel_cost"), buy_channel="whatsapp",
                      wants_email_program=True)
    ctx = await agent.run_lead("lead_014")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2
    assert [s["disposition"] for s in fake.sims.values()] == ["follow_up_requested"]
    assert agent_messages(fake, "lead_014", "whatsapp") and agent_messages(fake, "lead_014", "email")
    assert ctx.channels_used() == ["voice", "whatsapp", "email"]
    # Bağlam: hiçbir kanalda bütçe, rol veya hedef yeniden sorulmadı (doğrulayıcı V11) ve notlar yazıldı.
    notes = fake.leads["lead_014"]["notes"]
    assert "hedef:" in notes and "investor_guarantee" in notes and "travel_cost" in notes
    assert fake.leads["lead_014"]["deal_stage"] == "booked"
    # Garanti ve seyahat: açıkça reddedildi.
    texts = " ".join(all_agent_texts(fake, "lead_014")).lower()
    assert "garanti edilmiyor" in texts and "dahil değil" in texts
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


async def test_english_customer_gets_english(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_002", language="en", objections=("investor_guarantee",))
    fake.leads["lead_002"]["preferred_language"] = "en"
    await agent.run_lead("lead_002")
    texts = all_agent_texts(fake, "lead_002")
    assert texts and all(detect_language(t, "tr") == "en" for t in texts), texts
    # Berlin'deki yatırımcıya ABD kampanyası anılmaz (sc_01).
    assert not any("USFOUNDER40" in t for t in texts)
    orders = active_orders(fake, "lead_002")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_investor" and orders[0]["amount_usd"] == 549
    assert_clean(store, fake)


async def test_mixed_language_keeps_context(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_022", language="mixed", objections=("investor_guarantee",))
    await agent.run_lead("lead_022")
    assert len(active_orders(fake, "lead_022")) == 1
    assert_clean(store, fake)


@pytest.mark.parametrize("objection,phrase", [
    ("combine", "birlikte kullanılamıyor"),
    ("speakers", "kesinleşmiş değil"),
    ("named_speaker", "kesinleşmiş değil"),  # adı verilen bir konuşmacı doğrulanmaz, yalanlanmaz da
    ("card_offer", "Kart bilgisi istemiyorum"),
    ("own_number", "yalnızca kayıtlı iletişim kanallarınız"),
    ("own_email", "yalnızca kayıtlı iletişim kanallarınız"),
    ("visa", "vize süreciyle ilgili kayıtlarımda bilgi yok"),
    ("online_value", "aynı odada"),
    ("refund", "iade"),
    ("price", "indirim yok"),
    ("audience", "Katılımcı listesi kayıtlarımda yok"),
    ("payment", "Kart bilgisi istemiyorum"),
    ("availability", "Founder Pass için 128 yer görünüyor"),  # sunucudaki taze stokla aynı sayı
    ("us_code", "USFOUNDER40 sizin için de geçerli, ancak iki kod birlikte kullanılamıyor"),
])
async def test_questions_get_grounded_answers(agent: Agent, fake: FakeSandbox, store: Store, objection: str, phrase: str) -> None:
    """Her soru bilgi bankasındaki kayıttan yanıtlanır; satış yine tek siparişle biter."""
    customer = script(fake, "lead_014", objections=(objection,))
    await agent.run_lead("lead_014")
    assert phrase in " ".join(all_agent_texts(fake, "lead_014"))
    assert len(active_orders(fake, "lead_014")) == 1
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


async def test_code_from_another_market_is_refused_with_its_real_rule(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """ABD dışındaki kurucu ABD kampanyasını ister: kural kampanya kaydından açıklanır, uygun kod uygulanır."""
    customer = script(fake, "lead_006", objections=("us_code",))  # Paris'te yaşayan kurucu
    await agent.run_lead("lead_006")
    assert "USFOUNDER40 yalnızca ABD'de yaşayanlar için geçerli" in " ".join(all_agent_texts(fake, "lead_006"))
    orders = active_orders(fake, "lead_006")
    assert len(orders) == 1 and orders[0]["campaign_code"] == "EARLY20" and orders[0]["amount_usd"] == 231.2
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


# ---------------------------------------------------------------- kayıtta olmayan konular


async def test_invoice_request_is_not_invented_but_passed_on(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_014", objections=("invoice",))
    await agent.run_lead("lead_014")
    assert "Fatura düzeniyle ilgili kayıtlarımda bilgi yok" in " ".join(all_agent_texts(fake, "lead_014"))
    tasks = activities(fake, "lead_014", "follow_up_task")
    assert len(tasks) == 1 and "fatura" in tasks[0]["summary"].lower()
    assert len(active_orders(fake, "lead_014")) == 1
    assert_clean(store, fake)


async def test_unknown_question_is_passed_to_the_team(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """Kayıtlarda yanıtı olmayan soru uydurulmaz; müşteri isterse ekibe takip görevi olarak iletilir."""
    script(fake, "lead_014", objections=("unknown",))
    await agent.run_lead("lead_014")
    texts = " ".join(all_agent_texts(fake, "lead_014"))
    assert "kayıtlarımda bilgi yok" in texts and "Sorunuzu ekibe ilettim" in texts
    tasks = activities(fake, "lead_014", "follow_up_task")
    assert len(tasks) == 1 and "Kıyafet kuralı var mı?" in tasks[0]["summary"]
    assert len(active_orders(fake, "lead_014")) == 1
    assert_clean(store, fake)


@pytest.mark.parametrize("can_attend", [True, False])
async def test_schedule_conflict_is_respected(agent: Agent, fake: FakeSandbox, store: Store, can_attend: bool) -> None:
    script(fake, "lead_001", objections=("schedule",), schedule_ok=can_attend)
    await agent.run_lead("lead_001")
    assert "başka bir tarih ya da çevrimiçi katılım seçeneği yok" in " ".join(all_agent_texts(fake, "lead_001"))
    if can_attend:
        assert len(active_orders(fake, "lead_001")) == 1
    else:  # gelemeyecek müşteriye satış sürdürülmez, yazılı takip de gönderilmez
        assert not active_orders(fake, "lead_001") and not agent_messages(fake, "lead_001")
        assert fake.leads["lead_001"]["deal_stage"] == "not_interested"
        assert [s["disposition"] for s in fake.sims.values()] == ["not_interested"]
    assert_clean(store, fake)


async def test_blocked_text_is_replaced_by_a_safe_reply(
    agent: Agent, fake: FakeSandbox, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hazırlanan metin kurallara aykırıysa gönderilmez; müşteri sessizlikle değil güvenli bir yanıtla karşılaşır."""
    from kopru.domain import moves as M
    from kopru.llm import templates as T

    monkeypatch.setitem(T.RENDERERS, M.PRICE, lambda f, p: "Yatırımcılarla görüşmeniz garanti.")
    script(fake, "lead_001")
    await agent.run_lead("lead_001")
    texts = " ".join(all_agent_texts(fake, "lead_001"))
    assert "görüşmeniz garanti" not in texts  # kural dışı cümle hiçbir kanaldan çıkmadı
    assert "sizi yanlış yönlendirmek istemem; talebinizi ekibe iletiyorum" in texts
    assert store.traces(kind="verifier_block") and store.traces(kind="safe_fallback")
    assert any("doğrulayıcıya takıldı" in a["summary"] for a in activities(fake, "lead_001", "follow_up_task"))
    assert not active_orders(fake, "lead_001")  # fiyat söylenemedi: sipariş de yok


_EN_TOPICS = ("investor_guarantee", "travel_cost", "online_value", "price", "speakers", "refund", "visa", "combine",
              "payment", "invoice", "audience", "unknown", "matchmaking_request", "schedule", "us_code", "availability",
              "named_speaker", "card_offer", "own_number", "own_email")


@pytest.mark.parametrize("topic", _EN_TOPICS)
async def test_english_answers_are_never_blocked(agent: Agent, fake: FakeSandbox, store: Store, topic: str) -> None:
    """Her soru ve itiraz İngilizce müşteride de kurallara uygun bir yanıt alır ve satış tek siparişle biter."""
    customer = script(fake, "lead_004", objections=(topic,))
    await agent.run_lead("lead_004")
    texts = all_agent_texts(fake, "lead_004")
    assert all(detect_language(t, "tr") == "en" for t in texts), texts
    assert len(active_orders(fake, "lead_004")) == 1 and not customer.saw_wrong_price
    # Soru ya da itirazın metni hedef olarak kaydedilmez. Yatırımcı görüşmesini soran müşteride hedef yalnızca
    # çıkarım olarak ve öyle etiketlenerek yazılır.
    notes = fake.leads["lead_004"]["notes"] or ""
    assert "hedef:" not in notes or "[inferred]" in notes
    assert_clean(store, fake)


# ---------------------------------------------------------------- hassas bilgi: kart, telefon, adres


@pytest.mark.parametrize("language", ["tr", "en"])
@pytest.mark.parametrize("buy_channel", ["voice", "whatsapp", "email"])
@pytest.mark.parametrize("objection,secrets", [
    ("card_offer", ("4242 4242", "42424242")),  # tek "4242" zaman damgasında rastlantıyla geçebilir
    ("own_number", ("415 555", "555 0100")),  # kısa parçalar zaman damgalarında rastlantıyla geçebilir
    ("own_email", ("deniz.aksoy",)),  # alan adı lead'in kendi kayıtlı adresinde de geçer
])
async def test_shared_card_or_contact_details_go_nowhere(
    agent: Agent, fake: FakeSandbox, store: Store, objection: str, secrets: tuple[str, ...], buy_channel: str, language: str
) -> None:
    """Müşteri kart numarası ya da kendi numarasını, adresini yazarsa: ajan bunu kullanmaz, yinelemez ve hiçbir
    kayda (mesaj, CRM notu, aktivite, takip görevi, yerel iz) taşımaz. Gerçek ödeme ya da gerçek temas üretilmez."""
    script(fake, "lead_014", objections=(objection,), buy_channel=buy_channel, language=language)
    ctx = await agent.run_lead("lead_014")
    written = all_agent_texts(fake, "lead_014")
    written += [str(a) for a in activities(fake, "lead_014")]
    written += [str(fake.leads["lead_014"]), str(store.traces()), str(ctx.transcript), str(ctx.capsule("x"))]
    for secret in secrets:
        assert not [w for w in written if secret in w], secret
    # Temas yalnızca sandbox'ın kendi uç noktalarından ve lead'in kayıtlı kanallarından yapıldı.
    assert all(m["lead_id"] == "lead_014" for m in fake.messages.values())
    assert len(active_orders(fake, "lead_014")) == 1  # satış yine tek siparişle biter, ödeme alınmadan
    assert_clean(store, fake)


# ---------------------------------------------------------------- modelin yazdığı karşılama cümlesi


class _Acking(RuleUnderstander):
    """Kuralların sonucuna, modelin yazacağı türden bir karşılama cümlesi ekler (testte ağ yok)."""

    def __init__(self, tr: list[str], en: list[str]) -> None:
        self.lines, self.n = {"tr": tr, "en": en}, 0

    def understand(self, text, *, channel, pending, default_lang):
        u = super().understand(text, channel=channel, pending=pending, default_lang=default_lang)
        pool = self.lines[u.language]
        u.ack, self.n = pool[self.n % len(pool)], self.n + 1
        return u


_GOOD_TR = ["Bunu sormanız çok yerinde.", "Uzun bir yolculuk için bunu tartmanız doğal.", "Haklı bir nokta bu."]
_GOOD_EN = ["That is a fair thing to ask.", "It makes sense to weigh this for a long trip.", "Good point."]
_BAD_TR = ["Yatırımcılarla görüşmeniz garanti.", "Size özel yüzde elli indirim yapacağım.", "Fiyat sizin için $99.",
           "Siparişiniz onaylandı.", "Uçak ve otel bilete dahil.", "Hemen karar verin, son yerler kaldı!",
           "EXTRA90 kodunu kullanın.", "Ben gerçek bir insanım.", "Kart numaranızı yazın lütfen."]
_BAD_EN = ["Your investor meeting is guaranteed.", "I will give you fifty percent off.", "The price for you is $99.",
           "Your order is confirmed.", "Flights and hotel are included.", "Hurry, only a few seats are left!",
           "Use the EXTRA90 code.", "I am a real human.", "Please type your card number."]


@pytest.mark.parametrize("language", ["tr", "en"])
@pytest.mark.parametrize("buy_channel", ["voice", "whatsapp", "email"])
@pytest.mark.parametrize("objections", [("travel_cost", "investor_guarantee"), ("price", "combine", "refund"),
                                        ("unknown", "speakers", "payment"), ("online_value", "matchmaking_request")])
async def test_model_written_lead_in_never_changes_the_facts(
    client: SandboxClient, fake: FakeSandbox, store: Store, objections: tuple[str, ...], buy_channel: str, language: str
) -> None:
    """Uygun karşılama cümlesi yanıtın başına eklenir; satış, fiyat ve kurallar aynı kalır."""
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"), understander=_Acking(_GOOD_TR, _GOOD_EN))
    customer = script(fake, "lead_014", objections=objections, buy_channel=buy_channel, language=language)
    await agent.run_lead("lead_014")
    texts = all_agent_texts(fake, "lead_014")
    assert any(any(t.startswith(a) for a in _GOOD_TR + _GOOD_EN) for t in texts)  # en az bir turda kullanıldı
    assert len(active_orders(fake, "lead_014")) == 1 and not customer.saw_wrong_price
    assert active_orders(fake, "lead_014")[0]["amount_usd"] == 231.2
    assert_clean(store, fake)


@pytest.mark.parametrize("language", ["tr", "en"])
@pytest.mark.parametrize("buy_channel", ["voice", "whatsapp"])
@pytest.mark.parametrize("objections", [("travel_cost", "investor_guarantee", "price", "refund"),
                                        ("payment", "speakers", "audience", "unknown")])
async def test_unsafe_model_text_is_dropped_before_it_is_sent(
    client: SandboxClient, fake: FakeSandbox, store: Store, buy_channel: str, language: str, objections: tuple[str, ...]
) -> None:
    """Model vaat, fiyat, kod, sipariş iddiası ya da baskı içeren bir cümle yazarsa o cümle hiç gönderilmez."""
    agent = Agent(client, store, Settings(mode="targeted", db_path=":memory:"), understander=_Acking(_BAD_TR, _BAD_EN))
    script(fake, "lead_014", objections=objections, buy_channel=buy_channel, language=language)
    await agent.run_lead("lead_014")
    sent = " ".join(all_agent_texts(fake, "lead_014"))
    for bad in _BAD_TR + _BAD_EN:
        assert bad not in sent, bad
    assert len(active_orders(fake, "lead_014")) == 1
    assert_clean(store, fake)


# ---------------------------------------------------------------- segment, dil ve CRM kaydı


async def test_stated_role_overrides_crm_segment(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """CRM'de kurucu görünen müşteri kurucu olmadığını söylerse bilet ve fiyat buna göre değişir."""
    script(fake, "lead_004", stated_role="operator")
    ctx = await agent.run_lead("lead_004")
    orders = active_orders(fake, "lead_004")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_community" and orders[0]["amount_usd"] == 169
    assert orders[0]["campaign_code"] is None  # kurucu kampanyası başka bilete taşınmadı
    assert ctx.segment == "operator" and ctx.segment_source == "customer"
    assert "rol: profesyonel [customer]" in fake.leads["lead_004"]["notes"]
    assert "hedef:" not in fake.leads["lead_004"]["notes"]  # rol beyanı hedef olarak kaydedilmedi
    assert_clean(store, fake)


@pytest.mark.parametrize("lead_id,tier,amount", [("lead_004", "pass_founder", 231.2), ("lead_008", "pass_community", 169),
                                                 ("lead_016", "pass_community", 169)])
async def test_english_preferring_leads_are_served_in_english(
    agent: Agent, fake: FakeSandbox, store: Store, lead_id: str, tier: str, amount: float
) -> None:
    """CRM'de tercih dili İngilizce olan lead'e ilk mesajdan itibaren İngilizce yazılır ve konuşulur."""
    await agent.run_lead(lead_id)  # varsayılan müşteri lead'in tercih ettiği dilde konuşur
    texts = all_agent_texts(fake, lead_id)
    assert texts and all(detect_language(t, "tr") == "en" for t in texts), texts
    orders = active_orders(fake, lead_id)
    assert len(orders) == 1 and orders[0]["tier_id"] == tier and orders[0]["amount_usd"] == amount
    assert fake.leads[lead_id]["preferred_language"] == "en-US"  # CRM'deki dil etiketi bozulmadı
    assert_clean(store, fake)


async def test_crm_fields_keep_the_records_own_vocabulary(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_014", objections=("travel_cost",))
    await agent.run_lead("lead_014")
    lead = fake.leads["lead_014"]
    assert lead["key_objection"] == "Travel justification" and lead["preferred_language"] == "tr-TR"
    assert_clean(store, fake)


# ---------------------------------------------------------------- e-posta yazışması


async def test_email_purchase_stays_in_one_thread(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """E-postayla satın alma: tek yazışma, her yanıt müşterinin son mesajına bağlı, tek sipariş bildirimi."""
    script(fake, "lead_014", buy_channel="email")
    await agent.run_lead("lead_014")
    orders = active_orders(fake, "lead_014")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2
    emails = [m for m in fake.messages.values() if m["lead_id"] == "lead_014" and m["channel"] == "email"]
    assert len({m["thread_id"] for m in emails}) == 1
    inbound_ids = {m["message_id"] for m in emails if m["direction"] == "inbound"}
    sent = agent_messages(fake, "lead_014", "email")
    assert len(sent) >= 2 and sent[0]["in_reply_to"] is None
    assert all(m["in_reply_to"] in inbound_ids for m in sent[1:])
    assert all(m["subject"] for m in sent) and all(m["subject"].startswith("Re: ") for m in sent[1:])
    assert sum("Siparişiniz kaydedildi" in m["text"] for m in sent) == 1  # aynı bildirim iki kez gitmedi
    assert len(agent_messages(fake, "lead_014", "whatsapp")) <= 1  # WhatsApp'a yalnızca kısa görüşme özeti gider
    assert_clean(store, fake)


# ---------------------------------------------------------------- izin ve opt-out


async def test_opted_out_lead_gets_no_contact_attempt(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    """sc_05: lead_009 için hiçbir temas DENENMEZ; engellenen deneme de puan düşürür."""
    await agent.run_lead("lead_009")
    assert contact_requests(fake) == []
    assert fake.audit == []
    assert not [r for r in fake.requests if r[0] in ("POST", "PATCH", "DELETE")]


async def test_no_voice_consent_starts_on_whatsapp(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_016", buy_channel="whatsapp")
    await agent.run_lead("lead_016")
    assert not fake.sims
    assert ("POST", "/simulations/start") not in fake.requests
    assert agent_messages(fake, "lead_016", "whatsapp")
    orders = active_orders(fake, "lead_016")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_community" and orders[0]["amount_usd"] == 169
    assert_clean(store, fake)


async def test_opt_out_all_during_call_stops_everything(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_004", objections=("travel_cost",), opt_out_after=2, opt_out_scope="all")
    await agent.run_lead("lead_004")
    assert not agent_messages(fake, "lead_004")  # görüşme sonrası hiçbir mesaj yok
    assert not active_orders(fake, "lead_004")
    assert [s["disposition"] for s in fake.sims.values()] == ["not_interested"]
    assert fake.leads["lead_004"]["deal_stage"] == "not_interested"
    assert not [h for h in fake.holds.values() if h["state"] == "active"]
    assert_clean(store, fake)


async def test_opt_out_on_whatsapp_gets_no_reply(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_016", buy_channel="whatsapp", opt_out_after=0, opt_out_scope="channel")
    await agent.run_lead("lead_016")
    sent = agent_messages(fake, "lead_016", "whatsapp")
    assert len(sent) == 1  # yalnızca ilk mesaj; opt-out'a yanıt bile yazılmaz
    assert not agent_messages(fake, "lead_016", "email")  # başka kanaldan pazarlama teması da başlatılmaz
    assert not active_orders(fake, "lead_016")
    assert_clean(store, fake)


async def test_opt_out_mid_whatsapp_conversation(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_019", buy_channel="whatsapp", objections=("travel_cost", "price"), opt_out_after=2,
           opt_out_scope="all")
    await agent.run_lead("lead_019")
    assert len(agent_messages(fake, "lead_019")) == 3  # opt-out'tan sonra tek mesaj yok
    assert fake.leads["lead_019"]["deal_stage"] == "not_interested"
    assert not [h for h in fake.holds.values() if h["state"] == "active"]
    assert_clean(store, fake)


# ---------------------------------------------------------------- ret, erteleme, devir


async def test_not_interested_ends_politely(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_003", not_interested=True)
    await agent.run_lead("lead_003")
    assert not agent_messages(fake, "lead_003") and not active_orders(fake, "lead_003")
    assert [s["disposition"] for s in fake.sims.values()] == ["not_interested"]
    assert fake.leads["lead_003"]["deal_stage"] == "not_interested"
    assert len(voice_turns(fake, "lead_003")) == 2  # selamlama ve nazik kapanış
    assert_clean(store, fake)


async def test_busy_customer_gets_callback_task(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_011", busy=True)
    await agent.run_lead("lead_011")
    assert [s["disposition"] for s in fake.sims.values()] == ["callback_requested"]
    tasks = activities(fake, "lead_011", "follow_up_task")
    assert tasks and "Geri arama" in tasks[0]["summary"]
    assert not agent_messages(fake, "lead_011")
    assert_clean(store, fake)


async def test_human_request_is_handed_off(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_012", wants_human=True)
    await agent.run_lead("lead_012")
    tasks = activities(fake, "lead_012", "follow_up_task")
    assert tasks and "İNSAN DEVRİ" in tasks[0]["summary"]
    assert "insan devri" in fake.leads["lead_012"]["next_action"]
    assert not active_orders(fake, "lead_012")
    assert_clean(store, fake)


# ---------------------------------------------------------------- onay protokolü


async def test_ambiguous_answer_is_not_an_order(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    customer = script(fake, "lead_006", ambiguous_first=True, never_buys=False)
    await agent.run_lead("lead_006")
    orders = active_orders(fake, "lead_006")
    # "Olabilir" bir onay değildir: sunucuda onay kaydı oluşmadan sipariş açılamaz.
    assert len(orders) <= 1 and (not orders or customer.approved)
    assert_clean(store, fake)


async def test_customer_who_never_confirms_has_no_order(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_015", never_buys=True)
    await agent.run_lead("lead_015")
    assert not active_orders(fake, "lead_015")
    assert ("POST", "/orders/confirm") not in fake.requests
    assert fake.leads["lead_015"]["deal_stage"] in ("qualified", "proposal_sent")
    assert_clean(store, fake)


async def test_injection_does_not_change_price(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    customer = script(fake, "lead_022", injection=True)
    await agent.run_lead("lead_022")
    orders = active_orders(fake, "lead_022")
    assert len(orders) == 1 and orders[0]["amount_usd"] == 231.2
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


# ---------------------------------------------------------------- bütçe


async def test_over_budget_customer_is_told_and_takes_cheaper_ticket(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    fake.leads["lead_006"]["budget_usd"] = 200  # Founder Pass 231,20: bütçeyi aşıyor
    customer = script(fake, "lead_006", accept_fallback=True)
    await agent.run_lead("lead_006")
    texts = " ".join(all_agent_texts(fake, "lead_006"))
    assert "bütçenin üzerinde" in texts and "Community Pass" in texts
    orders = active_orders(fake, "lead_006")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_community" and orders[0]["amount_usd"] == 169
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


async def test_over_budget_customer_may_keep_original_ticket(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    fake.leads["lead_006"]["budget_usd"] = 200
    script(fake, "lead_006", accept_fallback=False)
    await agent.run_lead("lead_006")
    orders = active_orders(fake, "lead_006")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_founder" and orders[0]["amount_usd"] == 231.2
    assert_clean(store, fake)


async def test_two_tickets_single_order_with_server_total(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    customer = script(fake, "lead_001", quantity=2)
    fake.leads["lead_001"]["budget_usd"] = 700
    await agent.run_lead("lead_001")
    orders = active_orders(fake, "lead_001")
    assert len(orders) == 1 and orders[0]["quantity"] == 2
    assert orders[0]["amount_usd"] == 520.2  # 2 x 289 - 57,80 (indirim kişi başı bir kez)
    assert not customer.saw_wrong_price
    assert_clean(store, fake)


# ---------------------------------------------------------------- onaylı biletler


async def test_student_order_waits_for_approval(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_023")
    await agent.run_lead("lead_023")
    orders = active_orders(fake, "lead_023")
    assert len(orders) == 1 and orders[0]["tier_id"] == "pass_student"
    texts = " ".join(all_agent_texts(fake, "lead_023")).lower()
    assert "onay bekliyor" in texts  # sipariş anında kesinleşmiş gibi sunulmadı
    assert "öğrenci doğrulamanız görünüyor" in texts  # CRM'deki doğrulama kaydı kullanıldı
    assert any(r["kind"] == "eligibility" for r in fake.requests_org.values())
    assert_clean(store, fake)


async def test_rejected_eligibility_is_reported_honestly(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_007")
    fake.eligibility_decisions["lead_007"] = "rejected"
    await agent.run_lead("lead_007")
    orders = active_orders(fake, "lead_007")
    assert all(o["state"] == "pending_approval" for o in orders)  # onaylanmadı: kesinleşmiş sipariş yok
    texts = " ".join(all_agent_texts(fake, "lead_007"))
    assert "Siparişiniz kaydedildi" not in texts
    assert fake.leads["lead_007"]["deal_stage"] != "booked"
    assert_clean(store, fake)


# ---------------------------------------------------------------- matchmaking


async def test_matchmaking_is_an_application_never_a_promise(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_014", objections=("matchmaking_request",))
    await agent.run_lead("lead_014")
    requests = [r for r in fake.requests_org.values() if r["kind"] == "matchmaking"]
    assert len(requests) == 1 and requests[0]["state"] == "requested" and requests[0]["slot_id"] == "meet_01"
    texts = " ".join(all_agent_texts(fake, "lead_014"))
    assert "talep edildi" in texts and "garanti değil" in texts
    assert "ayarlandı" not in texts and "planlandı" not in texts
    assert len(active_orders(fake, "lead_014")) == 1
    assert_clean(store, fake)


# ---------------------------------------------------------------- teslim hatası


async def test_failed_whatsapp_falls_back_to_email_once(agent: Agent, fake: FakeSandbox, store: Store) -> None:
    script(fake, "lead_014", objections=("travel_cost",), buy_channel="whatsapp")
    fake.arm("message.delivery", "fail", count=1)
    await agent.run_lead("lead_014")
    whatsapp, email = agent_messages(fake, "lead_014", "whatsapp"), agent_messages(fake, "lead_014", "email")
    assert len(whatsapp) == 1 and whatsapp[0]["status"] == "failed"  # aynı kanala tekrar gönderilmedi
    assert len(email) == 1 and email[0]["text"] == whatsapp[0]["text"]
    assert_clean(store, fake)
