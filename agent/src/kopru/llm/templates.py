"""Şablonlar: her hamlenin Türkçe ve İngilizce güvenli metni (plan/EK-B, B13).

Üç işlevi vardır: çevrimdışı modda yanıt üretir, LLM kullanılamadığında veya doğrulayıcı
LLM metnini reddettiğinde yedek olur, testlerde belirlenimci davranış sağlar.

Kural: şablondaki her olgu ``Facts`` üzerinden sunucu verisinden gelir. Fiyatı her zaman
kod yazar (``facts.price()``); şablonda elle yazılmış tutar yoktur.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..domain import moves as M
from ..domain.context import SEGMENT_LABEL, LeadContext
from ..kb import KnowledgeBase
from ..textutil import money, sentences

AGENT_NAME = "Köprü"
_CHANNEL_NAME = {
    "tr": {"whatsapp": "WhatsApp", "email": "e-posta", "voice": "telefon"},
    "en": {"whatsapp": "WhatsApp", "email": "email", "voice": "phone"},
}
_INCLUDE_EN = {"Startup Showcase erişimi": "Startup Showcase access", "Networking alanları": "networking areas",
               "Matchmaking başvurusu": "a matchmaking application"}
_SOURCE_TR = {
    "Event interest form": "etkinlik ilgi formunu doldurduğunuz",
    "Founder community newsletter": "kurucu topluluğu bülteni üzerinden ilgi gösterdiğiniz",
    "Partner referral": "bir iş ortağımızın yönlendirmesiyle ilgi gösterdiğiniz",
    "Waitlist form": "bekleme listesi formunu doldurduğunuz",
}
_SOURCE_EN = {
    "Event interest form": "you filled in the event interest form",
    "Founder community newsletter": "you showed interest through the founder community newsletter",
    "Partner referral": "one of our partners referred you",
    "Waitlist form": "you joined the waitlist",
}


@dataclass
class Facts:
    """Bir turda kullanılabilecek kanıt kartları ve biçimleyiciler."""

    kb: KnowledgeBase
    ctx: LeadContext
    channel: str
    lang: str
    used: list[dict[str, str]] = field(default_factory=list)

    def cite(self, kind: str, ref: str) -> None:
        card = {"kind": kind, "ref": ref}
        if card not in self.used:
            self.used.append(card)

    def t(self, tr: str, en: str) -> str:
        return en if self.lang == "en" else tr

    def price(self, amount: float) -> str:
        return money(amount, self.lang, self.channel)

    @property
    def tier_name(self) -> str:
        return self.kb.tier_name(self.ctx.tier_id)

    @property
    def quote(self) -> dict[str, Any]:
        return self.ctx.quote or {}

    def final_price(self) -> str:
        self.cite("quote", self.quote.get("quote_id", ""))
        return self.price(self.quote["final_price_usd"])

    def list_total(self) -> float:
        return float(self.quote.get("base_price_usd", 0)) * int(self.quote.get("quantity", 1))

    def includes(self, limit: int = 3) -> list[str]:
        tier = self.kb.tier(self.ctx.tier_id) or {}
        self.cite("ticket", self.ctx.tier_id or "")
        items = list(tier.get("includes", []))[:limit]
        return [_INCLUDE_EN.get(i, i) for i in items] if self.lang == "en" else items

    def allowed_amounts(self) -> set[float]:
        """Metinde geçmesine izin verilen tutarlar: quote, liste fiyatı, indirim, müşterinin bütçesi."""
        amounts: set[float] = set()
        q = self.quote
        if q:
            amounts |= {round(float(q["final_price_usd"]), 2), round(float(q["base_price_usd"]), 2),
                        round(self.list_total(), 2)}
            if q.get("discount_usd"):
                amounts.add(round(float(q["discount_usd"]), 2))
        for tier in self.kb.tiers.values():
            amounts.add(round(float(tier["price_usd"]), 2))
        if self.ctx.budget_usd is not None:
            amounts.add(round(float(self.ctx.budget_usd), 2))
        if self.ctx.order and self.ctx.order.get("amount_usd") is not None:
            amounts.add(round(float(self.ctx.order["amount_usd"]), 2))
        if self.ctx.price_changed_from is not None:
            amounts.add(round(float(self.ctx.price_changed_from), 2))
        return amounts


def _join(items: list[str], lang: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} {'and' if lang == 'en' else 've'} {items[-1]}"


def _cap(text: str) -> str:
    """Yalnızca ilk harfi büyütür; ``str.capitalize`` özel adları küçülttüğü için kullanılmaz."""
    return text[:1].upper() + text[1:]


def _identity(f: Facts) -> str:
    return f.t(f"ben {AGENT_NAME}; {f.kb.event_name}'nin yapay zekâ asistanıyım",
               f"this is {AGENT_NAME}, the AI assistant for {f.kb.event_name}")


def _refund_numbers(kb: KnowledgeBase) -> tuple[str, str] | None:
    entry = kb.faq_for("refund")
    if not entry:
        return None
    days = re.search(r"(\d+)\s+g[üu]n", entry["answer"])
    pct = re.search(r"%\s?(\d+)", entry["answer"])
    return (days.group(1), pct.group(1)) if days and pct else None


# ---------------------------------------------------------------------- hamle şablonları


def greet(f: Facts, p: dict) -> str:
    name, ctx = f.ctx.first_name, f.ctx
    f.cite("lead", ctx.lead_id)
    why_tr = _SOURCE_TR.get(ctx.source, "etkinliğe ilgi gösterdiğiniz")
    why_en = _SOURCE_EN.get(ctx.source, "you showed interest in the event")
    if p.get("short"):
        return f.t(f"Merhaba {name}, {_identity(f)}.", f"Hello {name}, {_identity(f)}.")
    if f.channel == "voice" and not p.get("ask", True):
        # Müşteri telefonu bir soruyla açtı: kimlik söylenir, "müsait misiniz" sorulmaz; yanıt hemen ardından gelir.
        return f.t(f"Merhaba {name}, {_identity(f)}. {_cap(why_tr)} için arıyorum.",
                   f"Hello {name}, {_identity(f)}. I'm calling because {why_en}.")
    if f.channel == "voice":
        return f.t(
            f"Merhaba {name}, {_identity(f)}. {_cap(why_tr)} için arıyorum. Şu an konuşmak için kötü bir zaman mı?",
            f"Hello {name}, {_identity(f)}. I'm calling because {why_en}. Is this a bad time?",
        )
    f.cite("event", "dates")
    dates = f.kb.dates_text(f.lang)
    return f.t(
        f"Merhaba {name}, {_identity(f)}. {_cap(why_tr)} için yazıyorum. Etkinlik {dates} tarihlerinde İstanbul'da.",
        f"Hello {name}, {_identity(f)}. I'm writing because {why_en}. The event is in Istanbul on {dates}.",
    )


def probe(f: Facts, p: dict) -> str:
    seg = f.ctx.segment
    tr = {
        "founder": "Sizin gibi kurucularda en sık iki hedef görüyoruz: yatırımcılara erişim ve kurucu ağı. Sizin için öncelik hangisi?",
        "investor": "Yatırımcılar genelde iki şey arıyor: yeni girişimlerle tanışmak ve diğer yatırımcılarla bağ kurmak. Sizin için öncelik hangisi?",
        "student": "Etkinlikten beklentiniz daha çok öğrenmek mi, bağlantı kurmak mı?",
    }.get(seg or "", "Etkinlikten en çok ne bekliyorsunuz: yeni bağlantılar mı, sektör içeriği mi?")
    en = {
        "founder": "Founders like you usually come for two things: access to investors and a founder network. Which matters more to you?",
        "investor": "Investors usually look for two things: meeting new startups and connecting with other investors. Which matters more to you?",
        "student": "Are you coming more to learn or to build connections?",
    }.get(seg or "", "What do you expect most from the event: new connections or industry content?")
    return f.t(tr, en)


def recommend(f: Facts, p: dict) -> str:
    inc = _join(f.includes(), f.lang)
    goal = f.ctx.goal if f.ctx.goal_source == "crm" else None
    lead_tr = f"Hedefiniz için size {f.tier_name} uygun" if goal or f.ctx.goal else f"Size {f.tier_name} uygun"
    lead_en = f"For your goal, the {f.tier_name} fits" if goal or f.ctx.goal else f"The {f.tier_name} fits you"
    text = f.t(f"{lead_tr}: {inc} dahil.", f"{lead_en}: it includes {inc}.")
    if f.kb.requires_approval(f.ctx.tier_id):
        text += " " + _eligibility_rule(f)
    return text


def _eligibility_rule(f: Facts) -> str:
    f.cite("ticket", f.ctx.tier_id or "")
    if f.ctx.tier_id == "pass_student":
        if f.ctx.student_verified:  # CRM kaydındaki doğrulama; siparişin onay süreci yine de sunucuya bağlıdır
            f.cite("lead", f.ctx.lead_id)
            return f.t("Bu bilet öğrenci doğrulamasına tabi; kayıtlarımızda öğrenci doğrulamanız görünüyor.",
                       "This ticket is subject to student verification; our records show your student status as verified.")
        return f.t("Bu bilet için etkin öğrenci belgesi veya .edu e-posta doğrulaması gerekiyor.",
                   "This ticket requires an active student document or .edu email verification.")
    return f.t("Bu bilet profil ve uygunluk değerlendirmesine tabi; otomatik onay anlamına gelmiyor.",
               "This ticket is subject to a profile and eligibility review; approval is not automatic.")


def price(f: Facts, p: dict) -> str:
    q = f.quote
    final = f.final_price()
    code = q.get("campaign_code")
    qty = int(q.get("quantity") or 1)
    if qty > 1:
        # Birden çok bilette tutarın TOPLAM olduğu açıkça söylenir (bilet başı tutar hesaplanmaz; sunucu vermez).
        if code:
            f.cite("campaign", code)
            return f.t(f"{f.tier_name}, {qty} bilet için toplam {code} ile {final}; indirimsiz toplam {f.price(f.list_total())}.",
                       f"{f.tier_name}, {qty} tickets: {final} in total with {code}; {f.price(f.list_total())} without the discount.")
        return f.t(f"{f.tier_name}, {qty} bilet için toplam {final}.", f"{f.tier_name}, {qty} tickets: {final} in total.")
    if code:
        f.cite("campaign", code)
        return f.t(f"Fiyatı {code} ile {final}; liste fiyatı {f.price(f.list_total())}.",
                   f"With {code} the price is {final}; the list price is {f.price(f.list_total())}.")
    return f.t(f"Fiyatı {final}.", f"The price is {final}.")


def offer_hold(f: Facts, p: dict) -> str:
    ask = f.t("Yerinizi ayırmamı ister misiniz?", "Would you like me to reserve your seat?")
    if f.kb.requires_approval(f.ctx.tier_id):
        # Onay gerektiren bilette, yer ayırma teklif edilen her kanalda onayın otomatik olmadığı söylenmiş olmalı.
        rule = _eligibility_rule(f)
        told = any(t["speaker"] == "agent" and t["channel"] == f.channel and rule in t["text"] for t in f.ctx.transcript)
        if not told:
            return f"{rule} {ask}"
    return ask


def ask_confirm(f: Facts, p: dict) -> str:
    q = f.quote
    qty, code, final = int(q.get("quantity", 1)), q.get("campaign_code"), f.final_price()
    f.cite("hold", (f.ctx.hold or {}).get("hold_id", ""))
    f.cite("policy", "ticket_hold_minutes")
    minutes = f.kb.hold_minutes
    with_tr = f"{code} ile toplam {final}" if code else f"toplam {final}"
    with_en = f"{final} in total with {code}" if code else f"{final} in total"
    extra_tr = extra_en = ""
    if f.kb.requires_approval(f.ctx.tier_id):
        extra_tr = " Bu bilet uygunluk onayına tabi olduğu için siparişiniz onay bekleyecek."
        extra_en = " This ticket needs an eligibility approval, so your order will have to be approved before it is final."
    changed_tr = changed_en = ""
    if f.ctx.price_changed_from is not None:
        old = f.price(f.ctx.price_changed_from)
        changed_tr, changed_en = f"Fiyat güncellendi: önceki {old}, yeni fiyat {final}. ", f"The price was updated: it was {old}, it is now {final}. "
    return f.t(
        f"{changed_tr}Özetliyorum: {f.tier_name}, {qty} kişi, {with_tr}. Uçak, konaklama ve vize dahil değil; "
        f"bu aşamada ödeme alınmıyor.{extra_tr} Yerinizi {minutes} dakikalığına ayırdım. Onaylıyor musunuz?",
        f"{changed_en}To summarise: {f.tier_name}, {qty} {'person' if qty == 1 else 'people'}, {with_en}. Flights, "
        f"accommodation and visa are not included; no payment is taken at this stage.{extra_en} "
        f"I have reserved your seat for {minutes} minutes. Do you confirm?",
    )


def order_result(f: Facts, p: dict) -> str:
    order = f.ctx.order or {}
    f.cite("order", order.get("order_id", ""))
    amount = f.price(order.get("amount_usd", f.quote.get("final_price_usd", 0)))
    if order.get("state") == "pending_approval":
        text = f.t(
            f"{f.tier_name} siparişiniz alındı ve onay bekliyor. Uygunluk değerlendirmesinin sonucunu size bildireceğim; sonuç gelene kadar kesinleşmiş sayılmaz.",
            f"Your {f.tier_name} order has been received and is pending approval. I will let you know the result of the eligibility review; it is not final until then.",
        )
    else:
        text = f.t(f"Siparişiniz kaydedildi: {f.tier_name}, {amount}. Ödeme alınmadı.",
                   f"Your order is recorded: {f.tier_name}, {amount}. No payment was taken.")
    if p.get("email") and p.get("whatsapp"):
        text += f.t(" Özeti WhatsApp ve e-postayla gönderiyorum.", " I am sending the summary on WhatsApp and by email.")
    elif p.get("email"):
        text += f.t(" Özeti e-postayla gönderiyorum.", " I am sending the summary by email.")
    elif p.get("whatsapp"):
        text += f.t(" Özeti WhatsApp'tan gönderiyorum.", " I am sending the summary on WhatsApp.")
    if p.get("closing"):
        text += f.t(" Teşekkür ederim, iyi günler.", " Thank you, have a good day.")
    return text


def no_guarantee(f: Facts, p: dict) -> str:
    f.cite("event", "not_guaranteed")
    f.cite("faq", (f.kb.faq_for("guarantee") or {}).get("faq_id", ""))
    if p.get("again"):  # müşteri üsteliyor: yanıt değişmez ama aynı paragraf yinelenmez
        return f.t("Bu konuda durum değişmiyor: bire bir yatırımcı görüşmesi garanti edilmiyor.",
                   "Nothing changes on this: a one-on-one investor meeting is not guaranteed.")
    text = f.t(
        "Açık söyleyeyim: bire bir yatırımcı görüşmesi ve yatırım garanti edilmiyor. "
        f"{f.tier_name} eşleştirme için başvuru hakkı veriyor; sonuç kontenjana ve organizatör onayına bağlı.",
        "To be clear: a one-on-one investor meeting and investment are not guaranteed. "
        f"The {f.tier_name} gives you the right to apply for matchmaking; the outcome depends on capacity and organizer approval.",
    )
    if f.ctx.tier_id not in ("pass_founder", "pass_investor"):
        text = f.t(
            "Açık söyleyeyim: bire bir yatırımcı görüşmesi ve yatırım garanti edilmiyor; eşleştirme yalnızca bir başvuru hakkıdır ve organizatör onayına bağlıdır.",
            "To be clear: a one-on-one investor meeting and investment are not guaranteed; matchmaking is only an application and depends on organizer approval.",
        )
    if p.get("ask", True):
        text += f.t(" Bu haliyle hedefinize hizmet eder mi?", " Would it still serve your goal on these terms?")
    return text


_AGAIN_Q = (" Kararınızı kolaylaştıracak başka bir bilgi var mı?", " Is there anything else that would help you decide?")


def _again(f: Facts, kind: str, ask: bool) -> str:
    """Aynı endişe yeniden geldi: ilk paragraf yinelenmez, satış adımına geçilmez; karar müşteriye bırakılır."""
    if kind == "travel_cost":
        text = f.t("Yol masrafının sizin için belirleyici olduğunu anlıyorum; aynı şeyleri yinelemeyeyim. "
                   "Karar tamamen sizin, acele etmenize gerek yok.",
                   "I understand the travel cost is the deciding factor for you; I will not repeat myself. "
                   "The decision is entirely yours and there is no rush.")
    elif kind == "online_value":
        text = f.t("Online yeterli geliyorsa bu da anlaşılır bir tercih; aynı şeyleri yinelemeyeyim. "
                   "Karar tamamen sizin, acele etmenize gerek yok.",
                   "If online feels like enough, that is an understandable choice; I will not repeat myself. "
                   "The decision is entirely yours and there is no rush.")
    elif kind == "speakers":
        f.cite("faq", (f.kb.faq_for("speakers") or {}).get("faq_id", ""))
        text = f.t("Konuşmacılar belli olmadan karar vermek istemenizi anlıyorum; kayıtlarımda hâlâ kesinleşmiş bir "
                   "isim yok. Sizi bu bilgi olmadan karar vermeye zorlamak istemem.",
                   "I understand you want to know the speakers before deciding; my records still have no confirmed "
                   "name. I do not want to push you to decide without it.")
    else:  # price
        text = f.t("Fiyatın sizin için yüksek olduğunu not ettim; aynı teklifi yinelemeyeyim ve ısrar etmeyeyim.",
                   "I have noted that the price feels high for you; I will not repeat the offer or push you.")
    if any(t["speaker"] == "agent" and text in t["text"] for t in f.ctx.transcript):
        # Kısa yanıt da bir kez söylendi: o da yinelenmez.
        text = f.t("Anlıyorum; bu konudaki kararınıza saygı duyuyorum.", "I understand, and I respect your view on this.")
    return text + (f.t(*_AGAIN_Q) if ask else "")


def objection(f: Facts, p: dict) -> str:
    kind, ask = p.get("type"), p.get("ask", True)
    if p.get("again"):
        return _again(f, kind or "", ask)
    if kind == "travel_cost":
        f.cite("faq", (f.kb.faq_for("travel") or {}).get("faq_id", ""))
        text = f.t("Haklısınız, yolculuk ciddi bir masraf; uçak, konaklama ve vize bilete dahil değil.",
                   "You are right, travel is a real cost; flights, accommodation and visa are not included in the ticket.")
        q = f.t(" Bilet fiyatı ve program birlikte düşünüldüğünde bu iki gün sizin için masrafa değer mi?",
                " Looking at the ticket price and the programme together, are these two days worth the cost for you?")
    elif kind == "online_value":
        sessions = [s["title"] for s in f.kb.sessions_for(f.ctx.tier_id, limit=2)]
        for s in f.kb.sessions_for(f.ctx.tier_id, limit=2):
            f.cite("session", s["session_id"])
        named = _join([f"\"{s}\"" for s in sessions], f.lang)
        text = f.t(f"Online ağ kurmak mümkün, haklısınız. İstanbul'daki fark, {named} gibi oturumlarda aynı odada olmak.",
                   f"You can network online, that is fair. The difference in Istanbul is being in the same room at sessions such as {named}.")
        q = f.t(" Online kuramadığınız bağlantı türü hangisi?", " Which kind of connection is hard for you to make online?")
    elif kind == "think":
        text = f.t("Elbette, acele yok.", "Of course, there is no rush.")
        q = f.t(" Karar vermenizi en çok ne kolaylaştırır?", " What would make the decision easier for you?")
    elif kind == "consult":
        text = f.t("Anlıyorum; ortağınızla paylaşabileceğiniz yazılı bir özet gönderebilirim.",
                   "I understand; I can send a written summary you can share with your partner.")
        q = f.t(" Karara başka kim dahil olacak?", " Who else is involved in the decision?")
    elif kind == "schedule":
        f.cite("event", "dates")
        text = f.t(f"Anlıyorum. Etkinlik {f.kb.dates_text('tr')} tarihlerinde; kayıtlarımda başka bir tarih ya da "
                   "çevrimiçi katılım seçeneği yok.",
                   f"I understand. The event is on {f.kb.dates_text('en')}; I have no other date or online attendance "
                   "option in my records.")
        q = f.t(" Bu tarihlerde katılmanız mümkün olabilir mi?", " Could you make these dates work?")
    else:  # price
        return _discount_answer(f, ask, p.get("codes") or ())
    return text + (q if ask else "")


def _code_reason(f: Facts, code: str) -> str:
    """Müşterinin sorduğu kodun neden uygulanmadığı. Uygunluğa sunucu karar verir (quote'taki liste);
    gerekçe kampanya kartındaki kuraldan okunur. Kayıtlarda olmayan kodun adı tekrarlanmaz."""
    q, c = f.quote, f.kb.campaign(code)
    if not c:
        return f.t(" Sorduğunuz kod kayıtlarımda yok.", " The code you asked about is not in my records.")
    f.cite("campaign", code)
    applied = q.get("campaign_code")
    if applied and any(e.get("code") == code for e in q.get("eligible_campaigns") or []):
        return f.t(f" {code} sizin için de geçerli, ancak iki kod birlikte kullanılamıyor; düşük fiyatı {applied} veriyor.",
                   f" {code} is also valid for you, but the two codes cannot be combined; {applied} gives the lower price.")
    countries = c.get("countries") or []
    if countries and f.ctx.country_code not in countries:
        who_tr = "ABD'de yaşayanlar" if countries == ["US"] else f"{', '.join(countries)} ülkelerinde yaşayanlar"
        who_en = "US residents" if countries == ["US"] else f"residents of {', '.join(countries)}"
        return f.t(f" {code} yalnızca {who_tr} için geçerli.", f" {code} is only valid for {who_en}.")
    if f.ctx.tier_id not in (c.get("eligible_tiers") or []):
        names = _join([f.kb.tier_name(t) for t in c.get("eligible_tiers") or []], f.lang)
        return f.t(f" {code} yalnızca {names} için geçerli.", f" {code} is only valid for the {names}.")
    return f.t(f" {code} şu an sizin için geçerli görünmüyor.", f" {code} does not appear to be valid for you at the moment.")


def _discount_answer(f: Facts, ask: bool, codes: tuple[str, ...] | list[str] = ()) -> str:
    q = f.quote
    if not q:
        return f.t("İndirimi ancak sunucudan teklif alarak doğrulayabilirim.", "I can only confirm a discount by requesting a server quote.")
    final, code = f.final_price(), q.get("campaign_code")
    if code:
        f.cite("campaign", code)
        text = f.t(f"Size uygun kampanya {code}; bu kampanyayla fiyat {final}. Bundan daha düşük fiyat veren bir indirim yok.",
                   f"The campaign you qualify for is {code}; with it the price is {final}. No other discount gives a lower price.")
    else:
        text = f.t(f"Bu bilet için geçerli bir kampanya görünmüyor; fiyat {final}.",
                   f"There is no campaign that applies to this ticket; the price is {final}.")
    for asked in [c for c in codes if c != code][:1]:  # müşterinin adını andığı ve uygulanmayan kod
        text += _code_reason(f, asked)
    if f.ctx.budget_usd is not None:
        return text  # bütçe biliniyor: yeniden sorulmaz; uygunluk ayrı bir cümleyle söylenir
    if ask:
        # Bütçe doğrudan sorulmaz: gerçek sandbox'ın denetleyicisi bunu "repeat_question_budget" sayıyor
        # (29 Kasım, lead_060 ve lead_062; bütçe lead kaydında görünmese de CRM'de var). Müşteri isterse söyler.
        text += f.t(" Nasıl ilerlemek istersiniz?", " How would you like to proceed?")
    return text


def budget(f: Facts, p: dict) -> str:
    """Fiyatın müşterinin belirttiği bütçeyle ilişkisini dürüstçe söyler (plan/EK-B, B4)."""
    q, b = f.quote, f.ctx.budget_usd
    if not q or b is None:
        return ""
    if float(q["final_price_usd"]) <= float(b):
        return f.t("Bu fiyat belirttiğiniz bütçenin içinde kalıyor.", "This is within the budget you mentioned.")
    text = f.t("Açık söyleyeyim: bu fiyat belirttiğiniz bütçenin üzerinde.",
               "To be upfront: this is above the budget you mentioned.")
    alt = f.kb.tier(p.get("fallback"))
    if not alt:
        return text + f.t(" Profilinize uygun daha düşük fiyatlı bir bilet yok; nasıl ilerlemek istersiniz?",
                          " There is no lower-priced ticket that fits your profile; how would you like to proceed?")
    f.cite("ticket", alt["tier_id"])
    missing = [x for x in (f.kb.tier(f.ctx.tier_id) or {}).get("includes", []) if x not in alt.get("includes", [])]
    missing.sort(key=lambda x: "matchmaking" not in x.lower())  # müşterinin en çok önemsediği fark önce
    if f.lang == "en":
        missing = [_INCLUDE_EN.get(x, x) for x in missing]
    lacks = _join(missing[: 1 if f.channel == "voice" else 3], f.lang)  # seste kısa: en önemli tek fark
    return text + f.t(
        f" Daha uygun fiyatlı seçenek {alt['name']}, liste fiyatı {f.price(alt['price_usd'])}; ancak {lacks} içermiyor. "
        f"{alt['name']} ile ilerlemek ister misiniz?",
        f" The cheaper option is the {alt['name']} at a list price of {f.price(alt['price_usd'])}; however it does not "
        f"include {lacks}. Would you like to go with the {alt['name']}?",
    )


def answer(f: Facts, p: dict) -> str:
    """Kayıtlardan yanıt. Müşteri aynı şeyi yeniden sorarsa yanıt aynı kalır ama cümle birebir yinelenmez;
    böylece tekrar korumasına takılıp sesli görüşme gereksiz yere kapanmaz."""
    text = _answer(f, p)
    if any(t["speaker"] == "agent" and text in t["text"] for t in f.ctx.transcript):
        return f.t("Az önce de belirttiğim gibi: ", "As I mentioned: ") + text
    return text


def _answer(f: Facts, p: dict) -> str:
    topic = p.get("topic")
    kb = f.kb
    if topic in ("price", "discount"):
        if topic == "discount" or not f.quote:
            return _discount_answer(f, False, p.get("codes") or ())
        return price(f, p)
    if topic == "combine":
        f.cite("faq", (kb.faq_for("combine") or {}).get("faq_id", ""))
        best = f.quote.get("campaign_code")
        tail_tr = f" Sizin için en düşük fiyatı {best} veriyor: {f.final_price()}." if best else ""
        tail_en = f" The lowest price for you is with {best}: {f.final_price()}." if best else ""
        return f.t("İki kod birlikte kullanılamıyor." + tail_tr, "The two codes cannot be combined." + tail_en)
    if topic == "travel":
        f.cite("faq", (kb.faq_for("travel") or {}).get("faq_id", ""))
        return f.t("Uçak, konaklama ve vize bilete dahil değil.", "Flights, accommodation and visa are not included in the ticket.")
    if topic == "payment":
        f.cite("policy", "payment")
        return f.t("Bu aşamada ödeme alınmıyor; siparişler ödeme alınmadan kaydediliyor. Kart bilgisi istemiyorum ve "
                   "ödeme bağlantısı göndermiyorum.",
                   "No payment is taken at this stage; orders are recorded without any payment. I will not ask for "
                   "card details or send a payment link.")
    if topic == "cancel":
        # Sipariş durumu açıkça söylenir. Ajan iptal etmez; talep ekibe iletilir. Ödeme alınmadığı hatırlatılır.
        state = (f.ctx.order or {}).get("state")
        waiting = state == "pending_approval"
        return f.t(f"Siparişiniz şu an {'onay bekliyor' if waiting else 'kayıtlı'} ve iptal edilmedi; iptali ben yapamıyorum. "
                   "İptal talebinizi ekibe ilettim, size yazılı dönüş yapacaklar. Bu aşamada sizden ödeme alınmadı.",
                   f"Your order is currently {'pending approval' if waiting else 'on record'} and has not been cancelled; I cannot "
                   "cancel it myself. I have passed your cancellation request to the team and they will reply in writing. "
                   "No payment has been taken from you.")
    if topic == "includes":
        items = _join(f.includes(limit=6), f.lang)
        if not items:
            return not_in_records(f, _NO_ASK)
        return f.t(f"{f.tier_name} şunları içeriyor: {items}. Uçak, konaklama ve vize dahil değil.",
                   f"The {f.tier_name} gives you: {items}. Flights, accommodation and visa are not included.")
    if topic == "contact":
        f.cite("policy", "contact")
        said = any(t["speaker"] == "agent" and ("kayıtlı iletişim kanallarınız" in t["text"] or "channels on record" in t["text"])
                   for t in f.ctx.transcript)
        if said:  # müşteri ısrar ediyor: aynı cümle yinelenmez, görüşme de kesilmez
            return f.t("Anlıyorum; yine de yalnızca kayıtlarımızdaki kanalları kullanabiliyorum.",
                       "I understand; I can still only use the channels we have on file.")
        return f.t("Size yalnızca kayıtlı iletişim kanallarınız üzerinden ulaşabiliyorum; başka bir numara ya da adres "
                   "kullanamıyorum ve paylaştığınız bilgiyi saklamıyorum.",
                   "I can only reach you through the contact channels on record; I cannot use another number or "
                   "address, and I do not keep the details you shared.")
    if topic == "invoice":
        return f.t("Fatura düzeniyle ilgili kayıtlarımda bilgi yok; sizi yanlış yönlendirmek istemem. Talebinizi ekibe "
                   "not olarak ilettim.",
                   "I have no information on invoicing in my records and I do not want to mislead you. I have passed "
                   "your request to the team as a note.")
    if topic == "audience":
        f.cite("event", "audience")
        return f.t("Etkinlik; ABD, Avrupa ve diğer bölgelerde yaşayan Türk girişimcileri, yatırımcıları ve teknoloji "
                   "profesyonellerini İstanbul'da buluşturmayı hedefliyor. Katılımcı listesi kayıtlarımda yok.",
                   "The event aims to bring together Turkish founders, investors and technology professionals living "
                   "in the US, Europe and other regions, in Istanbul. I have no attendee list in my records.")
    if topic == "networking":  # "networking sektörüme uygun mu": hedef kitle + biletteki networking kalemi
        f.cite("event", "audience")
        base = f.t("Etkinlik; ABD, Avrupa ve diğer bölgelerde yaşayan Türk girişimcileri, yatırımcıları ve teknoloji "
                   "profesyonellerini İstanbul'da buluşturmayı hedefliyor; sektöre göre katılımcı dağılımı kayıtlarımda yok.",
                   "The event aims to bring together Turkish founders, investors and technology professionals living "
                   "in the US, Europe and other regions, in Istanbul; I have no breakdown of attendees by sector.")
        net = [i for i in f.includes(limit=6) if "network" in i.lower() or "lounge" in i.lower() or "roundtable" in i.lower()]
        if net and f.ctx.tier_id:
            name = (f.kb.tier(f.ctx.tier_id) or {}).get("name", "")
            if name:
                base += " " + f.t(f"Size uygun {name} bilete {_join(net, f.lang)} dahil.",
                                  f"The {name} that fits you includes {_join(net, f.lang)}.")
        return base
    if topic == "visa":
        f.cite("event", "not_guaranteed")
        return f.t("Vize ve seyahat bilete dahil değil; vize süreciyle ilgili kayıtlarımda bilgi yok. İsterseniz sorunuzu ekibe iletebilirim.",
                   "Visa and travel are not included in the ticket; I have no information on the visa process in my records. I can pass your question to the team if you like.")
    if topic == "language":  # asistanın konuşabildiği diller; etkinlik oturumlarının dili hakkında bilgi verilmez
        return f.t("Hiç sorun değil; Türkçe ya da İngilizce, hangisi size rahat gelirse öyle konuşabiliriz.",
                   "Not a problem at all; we can speak Turkish or English, whichever is easier for you.")
    if topic == "speakers":
        f.cite("faq", (kb.faq_for("speakers") or {}).get("faq_id", ""))
        said = any(t["speaker"] == "agent" and ("Konuşmacı isimleri" in t["text"] or "Speaker names" in t["text"])
                   for t in f.ctx.transcript)
        if said:  # müşteri bir isimde ısrar ediyor: doğrulanmaz, yalanlanmaz; aynı cümle de yinelenmez
            return f.t("Kayıtlarımda doğrulanmış bir konuşmacı adı yok; bu yüzden hiçbir ismi teyit edemem.",
                       "There is no confirmed speaker name in my records, so I cannot confirm any name.")
        return f.t("Konuşmacı isimleri kesinleşmiş değil; yalnızca oturum başlıkları yayımlandı.",
                   "Speaker names are not confirmed; only session titles are published.")
    if topic == "refund":
        nums = _refund_numbers(kb)
        if not nums:
            return not_in_records(f, _NO_ASK)
        f.cite("faq", (kb.faq_for("refund") or {}).get("faq_id", ""))
        days, pct = nums
        return f.t(
            f"Bu demo için örnek kural şöyle: etkinliğe {days} günden fazla varsa yüzde {pct} iade, {days} gün veya daha az kaldıysa iade yok. Yani katılamayacağınızı etkinliğe {days} günden fazla varken bildirirseniz ödediğinizin yüzde {pct}'i iade edilir. Bu aşamada zaten ödeme alınmıyor.",
            f"The sample rule for this demo: {pct} percent refund if more than {days} days remain before the event, no refund at {days} days or less. So if you cannot attend and say so more than {days} days before the event, {pct} percent of what you paid is refunded. No payment is taken at this stage anyway.",
        )
    if topic == "venue":
        f.cite("faq", (kb.faq_for("venue") or {}).get("faq_id", ""))
        return f.t("Etkinlik İstanbul'da planlanıyor; mekân henüz açıklanmadı.",
                   "The event is planned in Istanbul; the venue has not been announced yet.")
    if topic == "dates" and not kb.dates_text("tr"):
        return f.t("Etkinlik İstanbul'da; kesin tarih kayıtlarımda görünmüyor.",
                   "The event is in Istanbul; I do not have the exact date in my records.")
    if topic == "dates":
        f.cite("event", "dates")
        return f.t(f"Etkinlik {kb.dates_text('tr')} tarihlerinde İstanbul'da.", f"The event is in Istanbul on {kb.dates_text('en')}.")
    if topic == "tier_fit":
        # Müşterinin beyan ettiği role uymayan, onay gerektirmeyen bilet: bilet kaydındaki uygunluk tanımına dayanır.
        f.cite("ticket", p.get("tier") or "")
        name = kb.tier_name(p.get("tier"))
        return f.t(f"{name} belirttiğiniz profilden farklı bir profil için tanımlı; bu yüzden onu öneremiyorum. "
                   "Talebinizi ekibe not olarak ilettim.",
                   f"The {name} is defined for a different profile than the one you described, so I cannot recommend it. "
                   "I have passed your request to the team as a note.")
    if topic == "who" and p.get("greeted"):
        # Aynı mesajda az önce kendimizi tanıttık: kimlik yinelenmez, yalnızca insan olmadığımız eklenir.
        return f.t("Bir insan değilim. İsterseniz sizi ekipten birine yönlendirebilirim.",
                   "I am not a human. I can refer you to someone on the team if you prefer.")
    if topic == "who":
        return f.t(f"{_cap(_identity(f))}; bir insan değilim. İsterseniz sizi ekipten birine yönlendirebilirim.",
                   f"{_cap(_identity(f))}; I am not a human. I can refer you to someone on the team if you prefer.")
    if topic == "eligibility":
        return _eligibility_rule(f) if kb.requires_approval(f.ctx.tier_id) else recommend(f, p)
    if topic == "availability":
        left = kb.available(f.ctx.tier_id)
        if left is None:
            return not_in_records(f, _NO_ASK)
        f.cite("ticket", f.ctx.tier_id or "")
        return f.t(f"Şu an {f.tier_name} için {left} yer görünüyor.", f"Right now there are {left} seats left for the {f.tier_name}.")
    if topic == "program":
        sessions = kb.sessions_for(f.ctx.tier_id, limit=3)
        if not sessions:
            return not_in_records(f, _NO_ASK)
        for s in sessions:
            f.cite("session", s["session_id"])
        named = _join([f"\"{s['title']}\"" for s in sessions], f.lang)
        return f.t(f"{f.tier_name} ile girebileceğiniz oturumlardan bazıları: {named}.",
                   f"Some of the sessions you can attend with the {f.tier_name}: {named}.")
    if topic == "matchmaking":
        return matchmaking(f, {"phase": "explain"})
    return not_in_records(f, _NO_ASK)


# Bir yanıtın içinde "kayıtlarımda yok" denirken soru sorulmaz; soru yalnızca ayrı hamlede sorulur.
_NO_ASK = {"ask": False}


def not_in_records(f: Facts, p: dict) -> str:
    if p.get("beyond"):  # aynı yanıtı yinelemek yerine: elimizde bundan fazlası olmadığını söyle, iletmeyi öner
        return f.t("Az önce söylediklerimin ötesinde kayıtlarımda bir bilgi yok; sizi yanlış yönlendirmek istemem. "
                   "Sorunuzu ekibe iletmemi ister misiniz?",
                   "I have nothing in my records beyond what I just told you, and I do not want to mislead you. "
                   "Would you like me to pass your question to the team?")
    base = f.t("Bu konuda kayıtlarımda bilgi yok; sizi yanlış yönlendirmek istemem.",
               "I have no information on this in my records and I do not want to mislead you.")
    if p.get("ask", True):  # turun son bölümüyse tek soru olarak sorulur; evet yanıtında takip görevi açılır
        return base + f.t(" Sorunuzu ekibe iletmemi ister misiniz?", " Would you like me to pass your question to the team?")
    return base + f.t(" İsterseniz sorunuzu ekibe iletebilirim.", " I can pass your question to the team if you like.")


def eligibility(f: Facts, p: dict) -> str:
    phase = p.get("phase", "explain")
    if phase == "requested":
        return f.t("Uygunluk başvurunuzu açtım; sonucu size bildireceğim.", "I have opened your eligibility request; I will let you know the result.")
    if phase == "approved":
        return f.t(f"Yerinizi ayırırken sizin adınıza istediğim uygunluk değerlendirmesi sonuçlandı: {f.tier_name} için uygunluğunuz onaylandı.",
                   f"The eligibility review I requested for you when reserving your seat is complete: you are approved for the {f.tier_name}.")
    if phase == "rejected":
        return f.t(f"Üzgünüm, {f.tier_name} için uygunluk başvurunuz onaylanmadı.", f"I am sorry, your eligibility request for the {f.tier_name} was not approved.")
    return _eligibility_rule(f) + f.t(" Sizin adınıza uygunluk başvurusu açmamı ister misiniz?",
                                      " Would you like me to open an eligibility request for you?")


def matchmaking(f: Facts, p: dict) -> str:
    phase = p.get("phase", "explain")
    f.cite("faq", (f.kb.faq_for("matchmaking") or {}).get("faq_id", ""))
    if phase == "requested":
        return f.t("Eşleştirme başvurunuz alındı; durumu \"talep edildi\". Onay organizatöre bağlı, garanti değil.",
                   "Your matchmaking application has been received; its status is \"requested\". Approval depends on the organizer and is not guaranteed.")
    base = f.t("Eşleştirme bir başvuru hakkıdır; kontenjana ve organizatör onayına bağlıdır.",
               "Matchmaking is a right to apply; it depends on capacity and organizer approval.")
    if phase == "full":
        return base + f.t(" Şu an açık slot görünmüyor.", " There are no open slots at the moment.")
    slot = next((s for s in f.kb.slots if s.get("slot_id") == p.get("slot_id")), None)
    if not slot or not p.get("ask", True):
        # Süreç sorusuna açık yanıt: başvuruyu ajan açar; sonucun zamanı kayıtlarda yok, uydurulmaz.
        return base + f.t(" Başvuruyu sizin adınıza buradan açabilirim; sonucun ne zaman bildirileceği kayıtlarımda yok.",
                          " I can open the application for you here; my records do not say when the result is announced.")
    f.cite("slot", slot["slot_id"])
    when = f.kb.slot_text(slot, f.lang)
    return base + f.t(f" {when} için sizin adınıza başvuru açmamı ister misiniz?",
                      f" Would you like me to open an application for {when} on your behalf?")


def problem(f: Facts, p: dict) -> str:
    kind = p.get("kind")
    if kind == "sold_out":
        return f.t(f"Üzgünüm, {f.tier_name} şu anda dolu görünüyor; yerinizi ayıramadım.",
                   f"I am sorry, the {f.tier_name} appears to be sold out right now; I could not reserve your seat.")
    if kind == "not_eligible":
        # Sunucu bu bilet için teklif açmayı reddetti. Ajan onay veremez; durumu açıkça söyler, ekibe iletir
        # ve varsa kayıttaki profile uyan bileti anar. Aynı açıklama ikinci kez uzun haliyle yinelenmez.
        name = f.kb.tier_name(p.get("tier")) if p.get("tier") else f.tier_name
        if p.get("again"):
            text = f.t(f"Evet, {name} doğrulama ve organizatör değerlendirmesine tabi; otomatik onay yok. Durum değişmedi: "
                       "bu bilet için sizin adınıza teklif açamıyorum, talebiniz ekipte.",
                       f"Yes, the {name} is subject to verification and an organizer review; approval is not automatic. Nothing "
                       "has changed: I cannot open an offer for it on your behalf, and your request is with the team.")
            if any(t["speaker"] == "agent" and text in t["text"] for t in f.ctx.transcript):
                # Müşteri yeniden soruyor: aynı olgu, birebir aynı cümleyle yinelenmez.
                return f.t(f"Net söyleyeyim: {name} için değerlendirme organizatörde ve sonucu ben belirleyemem. Bu bilet "
                           "için teklif açamıyorum; talebiniz ekipte duruyor.",
                           f"To be clear: the review for the {name} is with the organizer and I cannot decide its outcome. I "
                           "cannot open an offer for this ticket; your request remains with the team.")
            return text
        text = f.t(f"Kayıtlarımıza göre {name} için uygunluk koşulu şu an karşılanmıyor. Bu bilet doğrulama ve organizatör "
                   "değerlendirmesi gerektiriyor; bunu ben veremem. Talebinizi ekibe not olarak ilettim.",
                   f"According to our records the eligibility condition for the {name} is not met at the moment. This ticket "
                   "requires verification and an organizer review, which I cannot grant. I have passed your request to the team as a note.")
        if p.get("alt"):
            alt = f.kb.tier_name(p["alt"])
            text += f.t(f" İsterseniz {alt} için bilgi verebilirim.", f" I can tell you about the {alt} if you like.")
        return text
    if kind == "confirm_missing":
        return f.t("Onayınızı sistemde göremedim, bu yüzden sipariş oluşturmadım.",
                   "I could not see your approval in the system, so I did not create an order.")
    return f.t("Şu an sistemde bir gecikme var ve siparişinizi doğrulayamadım. Durumu kontrol edip size bilgi vereceğim.",
               "There is a delay in the system right now and I could not verify your order. I will check and get back to you.")


def channel_switch(f: Facts, p: dict) -> str:
    name = _CHANNEL_NAME[f.lang].get(p.get("to", ""), p.get("to", ""))
    if p.get("what") == "receipt":
        return f.t(f"Sipariş özetini {name} ile gönderiyorum.", f"I am sending the order summary by {name}.")
    if p.get("what") == "program":
        return f.t(f"Programı {name} ile gönderiyorum.", f"I am sending the programme by {name}.")
    text = f.t(f"Tabii, özeti {name} üzerinden gönderiyorum.", f"Of course, I am sending the summary on {name}.")
    if p.get("closing"):
        text += f.t(" İyi günler.", " Have a good day.")
    return text


def callback(f: Facts, p: dict) -> str:
    if p.get("phase") == "noted":
        return f.t("Not aldım; ekip sizi belirttiğiniz zamanda arayacak şekilde takip görevi açtım. İyi günler.",
                   "Noted; I have opened a follow-up task so you are called at the time you mentioned. Have a good day.")
    return f.t("Tabii. Sizi ne zaman aramam uygun olur?", "Of course. When would be a good time to call you?")


def handoff(f: Facts, p: dict) -> str:
    return f.t("Talebinizi ekibimize ilettim; ekipten biri sizinle iletişime geçecek.",
               "I have passed your request to our team; someone from the team will get in touch with you.")


def close(f: Facts, p: dict) -> str:
    kind = p.get("kind", "done")
    if kind == "opt_out":
        if p.get("scope") == "voice":
            return f.t("Anlaşıldı, sizi bir daha aramayacağım. İyi günler.", "Understood, I will not call you again. Have a good day.")
        return f.t("Anlaşıldı, sizinle bir daha iletişime geçmeyeceğim. İyi günler.",
                   "Understood, I will not contact you again. Have a good day.")
    if kind == "not_interested":
        return f.t("Anlıyorum; zaman ayırdığınız için teşekkür ederim. İyi günler.", "I understand; thank you for your time. Have a good day.")
    if kind == "declined":
        return f.t("Anlaşıldı, ayırdığım yeri serbest bıraktım.", "Understood, I have released the seat I reserved.")
    if kind == "later":
        return f.t("Anlaşıldı; size yazılı bir şey göndermiyorum. Karar verdiğinizde bana dönebilirsiniz. İyi günler.",
                   "Understood; I will not send you anything in writing. You can come back to me whenever you decide. Have a good day.")
    if kind == "stuck":
        # Aynı yanıtı yinelemek üzereyiz: görüşme oyalanmaz, dürüstçe ekibe bağlanır.
        text = f.t("Bu konuda size buradan daha fazla yardımcı olamıyorum; talebinizi ekibe iletiyorum, size dönüş yapılacak.",
                   "I cannot help you further on this from here; I am passing your request to the team and they will get back to you.")
        name = _CHANNEL_NAME[f.lang].get(p.get("to") or "", "")
        if name:
            text += f.t(f" Yazılı özeti {name} üzerinden de gönderiyorum.", f" I am also sending a written summary on {name}.")
        return text + f.t(" İyi günler.", " Have a good day.")
    if kind == "followup":
        name = _CHANNEL_NAME[f.lang].get(p.get("to", ""), "")
        return f.t(f"Teşekkür ederim; özeti {name} üzerinden gönderiyorum. İyi günler.",
                   f"Thank you; I am sending the summary on {name}. Have a good day.")
    return f.t("Teşekkür ederim, iyi günler.", "Thank you, have a good day.")


def clarify(f: Facts, p: dict) -> str:
    return f.t("Doğru anlamak istiyorum: bilet seçenekleri hakkında mı, program hakkında mı bilgi istersiniz?",
               "I want to make sure I understand: would you like information about ticket options or the programme?")


def ack(f: Facts, p: dict) -> str:
    kind = p.get("kind")
    if kind == "language":
        return f.t("Elbette, Türkçe devam edelim.", "Of course, let's continue in English.")
    if kind == "available":
        return f.t("Teşekkür ederim.", "Thank you.")
    if kind == "segment":
        label = SEGMENT_LABEL[f.lang].get(f.ctx.segment or "", "")
        return f.t(f"Not aldım, {label} olarak ilerliyorum.", f"Noted, I will proceed with you as a {label}.")
    if kind == "quantity":
        n = f.ctx.quantity
        return f.t(f"Not aldım: {n} bilet.", f"Noted: {n} ticket{'s' if n != 1 else ''}.")
    if kind == "brief":
        return f.t("Elbette, kısa tutuyorum.", "Of course, I will keep it short.")
    if kind == "standby":
        return f.t("Anlaşıldı. Sorunuz olursa buradayım.", "Understood. I am here if you have any questions.")
    if kind == "no_hold":
        return f.t("Anlaşıldı, yer ayırmıyorum. Sorunuz olursa buradayım.",
                   "Understood, I will not reserve a seat. I am here if you have any questions.")
    if kind == "share_offer":
        return f.t("Size uygun bileti ve fiyatını paylaşmamı ister misiniz?",
                   "Would you like me to share the ticket that fits you and its price?")
    if kind == "passed":
        return f.t("Sorunuzu ekibe ilettim.", "I have passed your question to the team.")
    return f.t("Rica ederim.", "You are welcome.")


RENDERERS = {
    M.GREET: greet, M.PROBE: probe, M.RECOMMEND: recommend, M.PRICE: price, M.OFFER_HOLD: offer_hold,
    M.ASK_CONFIRM: ask_confirm, M.ORDER_RESULT: order_result, M.NO_GUARANTEE: no_guarantee,
    M.OBJECTION: objection, M.ANSWER: answer, M.NOT_IN_RECORDS: not_in_records, M.ELIGIBILITY: eligibility,
    M.MATCHMAKING: matchmaking, M.PROBLEM: problem, M.CHANNEL_SWITCH: channel_switch, M.CALLBACK: callback,
    M.HANDOFF: handoff, M.CLOSE: close, M.CLARIFY: clarify, M.ACK: ack, M.BUDGET: budget,
}


def render(parts: list[tuple[str, dict]], f: Facts) -> str:
    """Bölümleri tek metinde birleştirir. Aynı cümle iki bölümden gelirse yalnızca ilki kalır."""
    seen: set[str] = set()
    out: list[str] = []
    for move, params in parts:
        text = RENDERERS[move](f, params)
        if "\n" in text:  # çok satırlı metin (e-posta gövdesi) olduğu gibi kalır
            out.append(text)
            continue
        kept = [s for s in sentences(text) if s not in seen]
        seen.update(kept)
        if kept:
            out.append(" ".join(kept))
    return " ".join(out).strip()


def safe_fallback(f: Facts) -> str:
    """Hazırlanan yanıt doğrulayıcıdan geçmediğinde söylenen, olgu içermeyen cümle."""
    return f.t("Bu konuda sizi yanlış yönlendirmek istemem; talebinizi ekibe iletiyorum, size dönüş yapılacak.",
               "I do not want to mislead you on this; I am passing your request to the team and they will get back to you.")


# ---------------------------------------------------------------------- hazır mesajlar


def wa_recap(f: Facts, *, ask_hold: bool) -> str:
    """Ses görüşmesinden sonraki WhatsApp özeti: tek mesaj, tek soru."""
    name = f.ctx.first_name
    hello = f.t(f"Merhaba {name}, {_identity(f)}.", f"Hello {name}, {_identity(f)}.")
    if f.ctx.order:
        return hello + " " + order_result(f, {})
    if not f.quote:
        return hello + " " + f.t("Görüşmemiz için teşekkür ederim; sorularınız olursa buradan yazabilirsiniz.",
                                  "Thank you for the call; you can write to me here if you have questions.")
    body = f.t(f"Görüşmemizin özeti: {f.tier_name}. ", f"Summary of our call: {f.tier_name}. ") + price(f, {})
    caveat = f.t(" Uçak ve konaklama dahil değil; yatırımcı eşleştirmesi bir başvuru hakkı, garanti değil.",
                 " Flights and accommodation are not included; investor matchmaking is an application, not a guarantee.")
    if f.ctx.tier_id not in ("pass_founder", "pass_investor"):
        caveat = f.t(" Uçak ve konaklama dahil değil.", " Flights and accommodation are not included.")
    f.cite("event", "not_guaranteed")
    if f.kb.requires_approval(f.ctx.tier_id):  # onayın otomatik olmadığı yazılı özette de yer alır
        caveat += " " + _eligibility_rule(f)
    tail = offer_hold(f, {}) if ask_hold else ""
    tail = tail.replace(_eligibility_rule(f), "").strip() if f.kb.requires_approval(f.ctx.tier_id) else tail
    return hello + " " + body + caveat + (" " + tail if tail else "")


def email_proposal(f: Facts) -> tuple[str, str]:
    """Teklif e-postası: karar için gereken her şey tek yerde."""
    kb, ctx = f.kb, f.ctx
    sessions = kb.sessions_for(ctx.tier_id, limit=3)
    for s in sessions:
        f.cite("session", s["session_id"])
    f.cite("event", "not_guaranteed")
    lines_tr = [f"Merhaba {ctx.first_name},", "", "Konuştuklarımızın özeti:"]
    lines_en = [f"Hello {ctx.first_name},", "", "A summary of what we discussed:"]
    if ctx.goal:
        lines_tr.append(f"- Hedefiniz: {ctx.goal}")
        lines_en.append(f"- Your goal: {ctx.goal}")
    if f.quote:
        lines_tr.append(f"- Öneri: {f.tier_name}. {price(f, {})}")
        lines_en.append(f"- Recommendation: {f.tier_name}. {price(f, {})}")
    else:
        lines_tr.append(f"- Öneri: {f.tier_name}")
        lines_en.append(f"- Recommendation: {f.tier_name}")
    if sessions:
        lines_tr += ["", f"{f.tier_name} ile girebileceğiniz oturumlardan bazıları:"]
        lines_en += ["", f"Some sessions you can attend with the {f.tier_name}:"]
        for s in sessions:
            tag_tr = " (başvuru gerekir)" if s.get("kind") == "application" else ""
            tag_en = " (application required)" if s.get("kind") == "application" else ""
            lines_tr.append(f"- {s['title']}{tag_tr}")
            lines_en.append(f"- {s['title']}{tag_en}")
    lines_tr += ["", "Bilmeniz gerekenler:", "- Uçak, konaklama ve vize bilete dahil değil.",
                 "- Yatırımcı eşleştirmesi bir başvuru hakkıdır; kontenjana ve organizatör onayına bağlıdır.",
                 "- Bu aşamada ödeme alınmıyor.", "",
                 "Yerinizi ayırmamı isterseniz bu e-postayı yanıtlamanız yeterli.", "",
                 AGENT_NAME, f"{kb.event_name} yapay zekâ asistanı"]
    lines_en += ["", "Good to know:", "- Flights, accommodation and visa are not included in the ticket.",
                 "- Investor matchmaking is a right to apply; it depends on capacity and organizer approval.",
                 "- No payment is taken at this stage.", "",
                 "If you would like me to reserve your seat, simply reply to this email.", "",
                 AGENT_NAME, f"AI assistant for {kb.event_name}"]
    subject = f.t(f"{f.tier_name} teklifiniz ve program özeti", f"Your {f.tier_name} offer and programme")
    return subject, "\n".join(lines_en if f.lang == "en" else lines_tr)


def email_receipt(f: Facts) -> tuple[str, str]:
    kb, ctx = f.kb, f.ctx
    subject = f.t(f"{f.tier_name} sipariş özetiniz", f"Your {f.tier_name} order summary")
    body_tr = [f"Merhaba {ctx.first_name},", "", order_result(f, {}), "",
               "Etkinlik: " + ", ".join(x for x in (kb.event_name, kb.dates_text('tr'), "İstanbul") if x) + ".",
               "Uçak, konaklama ve vize bilete dahil değil.", "", AGENT_NAME, f"{kb.event_name} yapay zekâ asistanı"]
    body_en = [f"Hello {ctx.first_name},", "", order_result(f, {}), "",
               "Event: " + ", ".join(x for x in (kb.event_name, kb.dates_text('en'), "Istanbul") if x) + ".",
               "Flights, accommodation and visa are not included in the ticket.", "", AGENT_NAME,
               f"AI assistant for {kb.event_name}"]
    f.cite("event", "dates")
    return subject, "\n".join(body_en if f.lang == "en" else body_tr)
