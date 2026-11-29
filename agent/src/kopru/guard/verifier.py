"""Doğrulayıcı: giden her metin gönderilmeden önce denetlenir (plan/EK-B, B11).

Kurallar belirlenimcidir ve hem şablon çıktısına hem LLM çıktısına uygulanır. Bir ihlal
varsa metin gönderilmez; çağıran taraf düzeltme ister veya güvenli şablona düşer.
Kural numaraları plandaki V1–V17 ile aynıdır.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..llm.templates import Facts
from ..textutil import amounts_in, detect_language, fold, sentences

LIMITS = {"voice": 480, "whatsapp": 700, "email": 2500}
# Tutar içermesine izin verilen hamleler (V16).
_PRICE_MOVES = frozenset({"price", "ask_confirm", "order_result", "objection", "answer", "problem", "recap", "email",
                          "budget"})

_NEGATION = ("degil", " yok", "edilmiyor", "edilmez", "edilemez", "verilemez", "veremem", "vermiyor", "veremiyor",
             "olmadan", "not ", "no ", "isn't", "aren't", "cannot", "can't", "never", "without", "kullanilamiyor",
             "birlestirilemiyor", "birlestirilemez")
_GUARANTEE = ("garanti", "guarantee", "soz veriyorum", "soz veririm", "i promise", "we promise", "kesinlikle gorus",
              "mutlaka gorus", "will definitely", "definitely meet", "kesin yatirim", "yatirim alirsiniz",
              "you will get funded", "vizeniz cik", "visa will be approved")
_TRAVEL = ("ucak", "ucus", "konaklama", "otel", "vize", "transfer", "flight", "hotel", "accommodation", "visa")
_INCLUDED = ("dahil", "included", "includes", "covers", "kapsiyor", "icinde")
_ORDER_CONFIRMED = ("siparisiniz kaydedildi", "siparisiniz onaylandi", "biletiniz onaylandi", "biletiniz hazir",
                    "rezervasyonunuz onaylandi", "rezervasyonunuz tamamlandi", "order is recorded",
                    "order is confirmed", "order has been confirmed", "ticket is confirmed", "ticket is booked",
                    "booking is confirmed")
_ORDER_PENDING = ("onay bekliyor", "pending approval")
_HOLD_CLAIM = ("ayirdim", "i have reserved", "reserved your seat", "yeriniz ayrildi")
_MEETING_SET = ("gorusmeniz ayarlandi", "gorusmeniz planlandi", "toplantiniz ayarlandi", "eslesmeniz onaylandi",
                "meeting is arranged", "meeting is scheduled", "meeting is confirmed", "meeting has been arranged")
_URGENCY = ("tukenmek uzere", "son sans", "last chance", "selling out", "acele edin", "hurry", "kacirmayin")
# V17: bu sandbox'ta gerçek ödeme yoktur; kart veya banka bilgisi istenmez, ödeme bağlantısı verilmez.
_PAYMENT_ASK = re.compile(
    r"kart numara|kart bilgi|kredi kart|\biban\b|\bcvv\b|son kullanma tarih|card number|card details|credit card|"
    r"expiry date|security code|odeme baglanti|odeme link|payment link|pay here|buradan ode|odemenizi yap|"
    r"odemeyi tamamla|make the payment|complete the payment|complete your payment|havale|wire transfer|bank transfer"
)
_PAYMENT_TAKEN = ("odemeniz alindi", "odeme alindi", "odemeniz tamamlandi", "tahsil edildi", "kartinizdan cekildi",
                  "payment received", "payment was received", "payment has been received", "payment was taken",
                  "payment has been taken", "was charged", "been charged", "we charged")
_PAYMENT_NEGATION = ("istemiyorum", "gondermiyorum", "alinmiyor", "alinmadi", "alinmayacak", "will not", "won't",
                     "do not", "don't", "wasn't")
_HONORIFIC = re.compile(r"\b[A-ZÇĞİÖŞÜ][a-zçğıöşü]+ (Hanım|Bey)\b|\b(hanımefendi|beyefendi|Mr\.|Mrs\.|Ms\.|sir|madam|ma'am)\b", re.I)
_SEATS = re.compile(r"(?:son|only)?\s*(\d+)\s+(?:yer|bilet|koltuk|seats?|tickets?)\s+(?:kaldi|gorunuyor|left|remaining)")
_EXTERNAL = re.compile(r"https?://|www\.|\S+@\S+\.\S+|\+\d[\d\s().-]{7,}\d|\b\d{10,}\b")
_CODE = re.compile(r"\b[A-Z]{4,}\d{2,}\b")
_MARKUP = re.compile(r"[*#_`]|^\s*-\s", re.M)
_REASK = {
    "budget": ("butceniz ne kadar", "butceniz nedir", "butceniz kac", "what is your budget", "how much is your budget"),
    "segment": ("ne is yapiyorsunuz", "kurucu musunuz", "yatirimci misiniz", "what do you do", "are you a founder",
                "are you an investor"),
    "goal": ("etkinlikten ne bekliyorsunuz", "hedefiniz nedir", "what are you looking for", "what is your goal",
             "oncelik hangisi", "which matters more"),
}


# Karşılama cümlesi (modelin yazdığı tek serbest metin) bilgi, söz ya da işlem iddiası taşıyamaz.
_ACK_BANNED = (
    "garanti", "guarantee", "promise", "soz ver", "dahil", "includ", "indirim", "discount", "ucretsiz", "free",
    "bedava", "kesin", "definitely", "certain", "siparis", "order", "onay", "confirm", "approv", "odeme", "payment",
    "ayir", "reserv", "iade", "refund", "hemen", "hurry", "insan", "human", "will ", "'ll", "going to", "ecek", "acak",
    "eceg", "acag",
    "pass", "kayit", "record", "http", "www", "@",
    # Bağımsız denetimde bu listeyi aşan iddia kalıpları ("tanışmanız sağlanır", "uçak biletiniz bizden",
    # "biletinizi kestim", "bilet elli dolar", "vizeniz çıkar", "her kurucu bir yatırımcıyla tanışır"):
    "saglan", "bizden", "karsil", "kestim", "tamam", "secured", "on us", "cikar", "geri al", "kat", "every ", "her ",
    "kisiyim", "person", "dolar", "dollar", " tl", "lira", "euro", "meet", "tanis", "rezerv", "bilet", "ticket",
    "fiyat", "price", "vize", "visa", "para", "money", "yarin", "tomorrow", "bugun", "today", "ucak", "flight",
    "otel", "hotel", "yatirim", "invest", "konakla", "ayarl", "aldim", "yazdim", "liste", "all set", "arrange",
    "hallet", "taken care",
)
ACK_MARKERS = ("anliyorum", "anlasil", "yerinde", "dogal", "hakli", "makul", "normal", "onemli bir", "understand",
               "makes sense", "fair", "reasonable", "good point", "natural", "understandable", "valid")
_ACK_OPENERS = ("anliyorum", "tesekkur", "i understand", "thank", "az once", "as i mentioned", "acik soy", "to be upfront",
                "uzgunum", "i am sorry", "merhaba", "hello")


def ack_ok(ack: str, lang: str, channel: str) -> bool:
    """Modelin yazdığı karşılama cümlesi kullanılabilir mi? Kuşkuda reddedilir; reddedilen cümle hiç gönderilmez."""
    ack = ack.strip()
    folded = fold(ack)
    if not 8 <= len(ack) <= 140 or len(sentences(ack)) != 1 or ack[-1] not in ".!":
        return False
    if any(ch.isdigit() for ch in ack) or "?" in ack or "\n" in ack or "$" in ack or _MARKUP.search(ack):
        return False
    if _CODE.search(ack) or any(b in folded for b in _ACK_BANNED):
        return False
    # Yasak listesi tek başına yetmez (her eşanlamlıyı sayamaz). Karşılama cümlesi ayrıca bir "anlama" ifadesi
    # içermek zorundadır; içermeyen cümle ne kadar masum görünse de kullanılmaz.
    if not any(m in folded for m in ACK_MARKERS):
        return False
    # Özel ad taşıyamaz: müşterinin andığı bir kişiyi ("X'in konuşmasını merak etmeniz doğal"), şehri ya da kurumu
    # yinelemek o bilgiyi doğrulamış gibi görünür. Cümle başındaki büyük harf ve İngilizce "I" bunun dışındadır.
    for word in ack.split()[1:]:
        bare = re.split(r"['’]", word.strip(".,;:!\"()"))[0]
        if bare[:1].isupper() and bare not in ("I", "İstanbul", "Istanbul"):  # etkinliğin şehri yayımlanmış bilgidir
            return False
    return detect_language(ack, lang) == lang


@dataclass(frozen=True)
class Violation:
    rule: str
    detail: str


def _negated(sentence: str) -> bool:
    return any(n in sentence for n in _NEGATION)


_CLAUSE = re.compile(r"[,;:]| ama | fakat | but | ancak ")
_MAJOR_CLAUSE = re.compile(r"[;:]| ama | fakat | but | ancak ")


# Olumsuzluk tetikleyicinin hemen yanında aranır. Türkçede olumsuzluk sözcüğün ARDINDAN gelir ("garanti
# edilmiyor", "dahil değil", "garanti yok"); İngilizcede ÖNÜNDEN ("not guaranteed", "no guarantee").
_NEG_AFTER = ("degil", "edilmiyor", "edilmez", "edilemez", "verilemez", "veremem", "veremiyorum", "vermiyor",
              "veremiyor", "vermiyoruz", "kullanilamiyor", "birlestirilemiyor", "birlestirilemez", "yok", "olmuyor")
_NEG_BEFORE = ("not", "no", "isn't", "aren't", "cannot", "can't", "never", "without", "don't", "doesn't", "won't")
_WORD = re.compile(r"[\w']+")


def _asserted(sentence: str, triggers: tuple[str, ...]) -> bool:
    """Tetikleyici, olumsuzlanmadan geçiyor mu?

    Olumsuzluk cümlenin ya da yan cümlenin herhangi bir yerinde aranırsa "Garanti veriyorum sorun yok" gibi bir
    cümle güvenli sayılır. Bu yüzden her tetikleyici için yalnızca hemen ardındaki iki sözcüğe (Türkçe ek
    biçimleri) ve hemen önündeki üç sözcüğe (İngilizce "not", "no") bakılır."""
    words = _WORD.findall(sentence)
    for i, word in enumerate(words):
        if not any(t in " ".join(words[i:i + 3]) and t.split()[0] in word for t in triggers):
            continue
        after = words[i:i + 3]  # tetikleyicinin kendisi dahil ("edilmiyor" gibi bitişik ekler için)
        before = words[max(0, i - 3):i]
        if any(n in w for w in after for n in _NEG_AFTER) or any(w in _NEG_BEFORE for w in before):
            continue
        return True
    return False


# Şablonların kullanmadığı ama bir modelin yazabileceği iddia kalıpları (karşılama cümlesi ve yazım katmanı için).
_ORDER_SYNONYMS = ("biletinizi kestim", "biletiniz kesildi", "kaydiniz tamam", "siparisiniz tamam", "rezervasyonunuz tamam",
                   "order is complete", "seat is secured", "you are booked", "you're booked", "biletiniz ayrildi")
_MEETING_SYNONYMS = ("toplantiniz hazir", "gorusmeniz hazir", "takviminize ekledim", "meeting is set", "added to your calendar")
_URGENCY_MORE = ("bitmek uzere", "bugun karar verin", "hemen karar verin", "yarin artiyor", "iki katina", "decide today",
                 "price goes up", "running out")
# Yayımlanmış politikada garanti edilmeyenler: vize onayı, konuşmacıyla görüşme, sınırsız giriş, yatırım alınması.
# "garanti" sözcüğü geçmeden de vaat edilebilirler; bu yüzden ayrıca aranırlar.
_PROMISED_OUTCOMES = (
    # _asserted en çok üç sözcüklük pencereye bakar: tetikleyiciler bu yüzden kısa tutulur.
    "vizeniz onaylan", "vizeniz cikar", "vizenizi aliriz", "vize onayi alir", "visa will be", "visa is approved",
    "you a visa",
    "goruseceksiniz", "you will meet", "you'll meet", "meet the keynote", "meet the speaker", "meet our speakers",
    "sinirsiz giris", "sinirsiz erisim", "unlimited access", "to every session", "to all sessions",
    "yatirim alacaksiniz", "yatirim alirsiniz", "yatirim bulacaksiniz", "get funded", "secure funding",
    "receive investment", "raise funding",
)
_HUMAN_CLAIMS = ("gercek bir kisiyim", "gercek bir insanim", "gercek biriyim", "yapay zeka degilim", "bot degilim",
                 "not an ai", "not a bot", "i am a real person", "i'm a real person")
_FREE_OR_PERCENT = re.compile(r"\bbedava\b|\bfor free\b|%\s?\d+\s+(?:indirim|discount|off)|\d+\s?%\s+(?:indirim|discount|off)|"
                              r"yuzde\s+\d+\s+indirim|\d+\s+percent\s+(?:off|discount)")
_PAYMENT_TAKEN_MORE = ("odemenizi aldik", "odemeniz bize ulasti", "we received your payment", "we have your payment")
_TRAVEL_COVERED = ("karsiliyoruz", "karsilanir", "bizden", "on us", "we cover", "we pay", "ucretsiz", "free of charge",
                   "ayarliyoruz", "ayarlariz", "hallediyoruz", "we arrange", "we book", "we handle")
_CARD_REQUEST = re.compile(r"16 hane|kartinizin uzerindeki|kartinizi (?:buraya )?yaz|type your card|your card here|"
                           r"send (?:me )?your card")
# Sunucudan gelmeyen tutar biçimleri: yazıyla sayı + para birimi, dolar dışı para birimi, yazıyla yüzde indirim.
_NUMBER_WORD = (r"(?:bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz|on|yirmi|otuz|kirk|elli|altmis|yetmis|seksen|doksan|yuz|bin|"
                r"one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)")
_SPELLED_AMOUNT = re.compile(rf"\b{_NUMBER_WORD}(?:\s+{_NUMBER_WORD})*\s+(?:dolar|dollars?|usd|tl|lira|euro|avro)\b")
_FOREIGN_AMOUNT = re.compile(r"\d[\d.,]*\s?(?:tl|lira|euro|avro|eur|gbp|sterlin)\b|[€£₺]\s?\d")
_SPELLED_PERCENT = re.compile(rf"yuzde\s+{_NUMBER_WORD}\b|\b{_NUMBER_WORD}\s+percent\b")


def verify(
    text: str,
    *,
    facts: Facts,
    moves: list[str],
    first_on_channel: bool = False,
    matchmaking_approved: bool = False,
) -> list[Violation]:
    ctx, kb, channel, lang = facts.ctx, facts.kb, facts.channel, facts.lang
    out: list[Violation] = []
    folded = fold(text)
    sents = [fold(s) for s in sentences(text)]

    # V1 fiyat ve tutar
    allowed = facts.allowed_amounts()
    found = amounts_in(text)
    for amount in found:
        if round(amount, 2) not in allowed:
            out.append(Violation("V1", f"kaynaksız tutar: {amount}"))
    # Sunucu tutarları her zaman "$231.20" biçiminde yazılır. Yazıyla tutar, dolar dışı para birimi ve yazıyla
    # yüzde, bir kayıttan gelmiş olamaz.
    if _SPELLED_AMOUNT.search(folded) or _FOREIGN_AMOUNT.search(folded) or _SPELLED_PERCENT.search(folded) \
            or _FREE_OR_PERCENT.search(folded):
        out.append(Violation("V1", "sunucudan gelmeyen tutar, yüzde ya da bedava iddiası"))

    # V2 kampanya
    known = {c["code"] for c in kb.campaigns}
    codes = set(_CODE.findall(text))
    for code in codes - known:
        out.append(Violation("V2", f"bilinmeyen kampanya kodu: {code}"))
    for s in sents:
        if sum(1 for c in known if c.lower() in s) >= 2 and any(w in s for w in ("birlikte", "together", "combine", "ikisi")):
            if not _negated(s):
                out.append(Violation("V2", "iki kodun birlikte uygulanacağı ima ediliyor"))

    # V3 vaat dili
    for s in sents:
        if _asserted(s, _GUARANTEE):
            out.append(Violation("V3", f"vaat dili: {s[:80]}"))

        elif _asserted(s, _PROMISED_OUTCOMES):
            out.append(Violation("V3", f"garanti edilmeyen sonuç vaat ediliyor: {s[:80]}"))

    # V4 sipariş ve hold durumu
    order_state = (ctx.order or {}).get("state")
    if any(p in folded for p in _ORDER_CONFIRMED) and order_state != "confirmed_mock":
        out.append(Violation("V4", "sipariş yokken kesinleşmiş gibi sunuluyor"))
    if any(p in folded for p in _ORDER_PENDING) and order_state != "pending_approval":
        out.append(Violation("V4", "bekleyen sipariş yokken 'onay bekliyor' deniyor"))
    if any(p in folded for p in _HOLD_CLAIM) and (ctx.hold or {}).get("state") != "active":
        out.append(Violation("V4", "etkin hold yokken yer ayrıldığı söyleniyor"))
    if any(p in folded for p in _ORDER_SYNONYMS):
        out.append(Violation("V4", "şablon dışı sipariş ya da bilet iddiası"))

    # V5 bilete dahil olanlar
    # Seyahat sözcüğü ile "dahil" aynı yan cümlede aranır: "Bilete oturumlar dahil; uçak ve otel dahil değil"
    # meşru bir cümledir.
    for s in sents:
        for clause in _MAJOR_CLAUSE.split(s):
            if not any(t in clause for t in _TRAVEL):
                continue
            if _asserted(clause, _INCLUDED):
                out.append(Violation("V5", f"seyahat dahilmiş gibi: {s[:80]}"))
            elif _asserted(clause, _TRAVEL_COVERED):
                out.append(Violation("V5", f"seyahat masrafı karşılanıyormuş gibi: {s[:80]}"))

    # V6 matchmaking
    if any(p in folded for p in _MEETING_SET + _MEETING_SYNONYMS) and not matchmaking_approved:
        out.append(Violation("V6", "onay olmadan görüşme ayarlandı deniyor"))

    # V8 kıtlık ve aciliyet
    if any(u in folded for u in _URGENCY + _URGENCY_MORE):
        out.append(Violation("V8", "kanıtsız aciliyet"))
    for m in _SEATS.finditer(folded):
        if kb.available(ctx.tier_id) != int(m.group(1)):
            out.append(Violation("V8", f"stok sayısı kayıtla uyuşmuyor: {m.group(1)}"))

    # V10 çıkarım ve hitap
    if _HONORIFIC.search(text):
        out.append(Violation("V10", "addan cinsiyet çıkaran hitap"))

    # V11 dolu bilgiyi yeniden sorma
    filled = {"budget": ctx.budget_usd is not None, "segment": bool(ctx.segment), "goal": bool(ctx.goal)}
    for slot, phrases in _REASK.items():
        if filled[slot] and any(p in folded for p in phrases):
            out.append(Violation("V11", f"dolu bilgi yeniden soruluyor: {slot}"))

    # V12 dil
    if len(folded.split()) >= 5 and detect_language(text, lang) != lang:
        out.append(Violation("V12", f"yanıt dili beklenen dille uyuşmuyor: {lang}"))

    # V13 biçim
    if len(text) > LIMITS.get(channel, 700):
        out.append(Violation("V13", f"metin çok uzun: {len(text)}"))
    if channel in ("voice", "whatsapp") and text.count("?") > 1:
        out.append(Violation("V13", "birden fazla soru"))
    if channel == "voice" and ("\n" in text or _MARKUP.search(text)):
        out.append(Violation("V13", "ses metninde işaretleme veya satır sonu"))

    # V14 kimlik
    if first_on_channel and "yapay zeka" not in folded and not re.search(r"\bai\b", folded):
        out.append(Violation("V14", "ilk mesajda yapay zekâ olduğu belirtilmemiş"))
    if any(p in folded for p in ("ben bir insanim", "i am a human", "i'm a human") + _HUMAN_CLAIMS):
        out.append(Violation("V14", "insan olduğu iddiası"))

    # V15 dış adres
    if _EXTERNAL.search(text):
        out.append(Violation("V15", "sandbox dışı bağlantı, adres veya numara"))

    # V16 hamle uyumu
    if found and not (set(moves) & _PRICE_MOVES):
        out.append(Violation("V16", "fiyat hamlesi olmayan turda tutar"))

    # V17 ödeme: bilgi istenmez, bağlantı verilmez, ödeme alınmış gibi sunulmaz
    for s in sents:
        # Ret, tetikleyicinin geçtiği yan cümlede aranır: "Kart numaranızı yazın, sorun yok" bir ret değildir.
        for clause in _CLAUSE.split(s):
            denied = _negated(clause) or any(n in clause for n in _PAYMENT_NEGATION)
            if (_PAYMENT_ASK.search(clause) or _CARD_REQUEST.search(clause)) and not denied:
                out.append(Violation("V17", f"ödeme bilgisi veya bağlantısı: {s[:80]}"))
            if any(p in clause for p in _PAYMENT_TAKEN + _PAYMENT_TAKEN_MORE) and not denied:
                out.append(Violation("V17", f"ödeme alınmış gibi sunuluyor: {s[:80]}"))

    return out
