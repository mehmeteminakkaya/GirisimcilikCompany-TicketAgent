"""Müşteriyi anlama: yapılandırılmış sonuç ve kural tabanlı uygulama (plan/EK-B, B8–B9, B12).

``Understanding`` hem kural tabanlı anlayıcının hem de LLM anlayıcısının ürettiği ortak
yapıdır. Kural tabanlı sürüm çevrimdışı çalışır, testlerde belirlenimcidir ve LLM
kullanılamadığında yedek olarak devreye girer.

Sipariş onayı için ayrı ve açık bir alan (``purchase``) kullanılır: "konuşma olumlu muydu?"
sorusu "müşteri açıkça onayladı mı?" sorusunun yerine geçmemelidir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..textutil import detect_language, fold


@dataclass
class Understanding:
    language: str = "tr"
    wants_language: str | None = None
    purchase: str = "none"  # none | interest | intent | explicit_yes | explicit_no
    opt_out: str | None = None  # "voice" | "whatsapp" | "email" | "all"
    not_interested: bool = False
    handoff: bool = False
    busy: bool = False
    thanks: bool = False
    available: bool | None = None
    questions: list[str] = field(default_factory=list)
    objections: list[str] = field(default_factory=list)
    slots: dict[str, Any] = field(default_factory=dict)
    wants_channel: str | None = None
    wants_program: bool = False
    injection: bool = False
    callback_note: str | None = None
    affirm: bool = False
    negate: bool = False
    hedge: bool = False
    codes: list[str] = field(default_factory=list)  # müşterinin adını andığı kampanya kodları
    declines_followup: bool = False  # "özet göndermeyin, ben dönerim": yazılı takip istemiyor (opt-out değil)
    other_question: bool = False  # model: bilinen konulara girmeyen bir soru da var
    ack: str | None = None  # model yazdıysa: yanıtın başına eklenecek kısa karşılama cümlesi (bilgi içermez)


def _has(text: str, *needles: str) -> bool:
    return any(n in text for n in needles)


_CODE = re.compile(r"\b[a-z]{4,}\d{2,}\b")  # katlanmış metinde kampanya kodu biçimi (early20)
# Kısa kelimeler başka kelimelerin içinde geçebildiği için ("tamam" içinde "ama") kelime sınırıyla aranır.
_HEDGE = re.compile(
    r"\b(ama|fakat|but|olabilir|maybe|belki|perhaps|dusuneyim|dusunmem|bakalim|sonra|later|once|first)\b"
    r"|emin degil|not sure|think about"
)
_AFFIRM = re.compile(r"\b(evet|onayliyorum|onaylarim|onay veriyorum|tamamdir|yes|yep|yeah|i confirm|confirm|confirmed|go ahead)\b")
# Tek başına söylendiğinde olumlu sayılan kısa yanıtlar ("Tamam.", "OK").
_SOFT_AFFIRM = re.compile(r"^\W*(tamam|olur|peki|ok|okay|sure|tabii)\W*$")
_NEGATE = re.compile(r"\b(hayir|istemiyorum|vazgectim|vazgeciyorum|iptal|no|nope|not now|don't|do not)\b")
_INTENT = ("almak istiyorum", "aliyorum", "alayim", "alacagim", "satin al", "kaydolmak", "kayit olmak",
           "yerimi ayir", "ayirin", "ayirabilirsiniz", "i'll take", "i will take", "would like to buy",
           "want to buy", "let's do it", "sign me up", "book it", "reserve", "i'm in", "count me in")

_OPT_ALL = ("iletisime gecmeyin", "benimle iletisim", "listeden cikar", "listenizden cikar", "unsubscribe",
            "do not contact", "don't contact", "stop contacting", "remove me", "rahatsiz etmeyin",
            "rahat birak", "leave me alone", "stop sending me", "stop bothering", "pesimi birak", "numarami silin",
            "kaydimi silin", "off your list", "take me off")
_OPT_VOICE = ("aramayin", "arama yapmayin", "don't call", "do not call", "stop calling", "no more calls")
_NO_FOLLOWUP = ("gondermenize gerek yok", "gondermeye gerek yok", "ozete gerek yok", "ozet istemiyorum", "gondermeyin",
                "ben donerim", "ben size donerim", "ben haber veririm", "kendim donerim", "ben ararim", "no need to send",
                "don't send", "do not send", "i'll get back to you", "i will get back to you", "i'll reach out",
                "i will reach out", "i'll let you know", "i will let you know")
_OPT_WA = ("whatsapp'tan yazmayin", "whatsapptan yazmayin", "mesaj atmayin", "mesaj gondermeyin", "yazmayin",
           "whatsapp'tan bir sey gondermeyin", "whatsapp'tan gondermeyin", "whatsapptan gondermeyin", "whatsapp'a yazmayin",
           "bu kanaldan yazmayin", "bu kanaldan bana bir daha yazmayin",
           "stop messaging", "don't message", "do not message", "stop texting", "don't text", "do not text",
           "mesaj istemiyorum", "no more messages")
_OPT_EMAIL = ("e-posta gondermeyin", "eposta gondermeyin", "mail atmayin", "mail gondermeyin", "do not email",
              "don't email", "stop emailing", "e-posta atmayin", "eposta atmayin", "e-posta istemiyorum",
              "e-posta da istemiyorum", "eposta istemiyorum", "mail istemiyorum", "no emails", "no more emails",
              "mail de atmayin", "mail de gondermeyin", "e-posta da atmayin", "e-posta da gondermeyin")

_TOPICS: dict[str, tuple[str, ...]] = {
    "combine": ("birlikte kullan", "birlestir", "combine", "both codes", "together", "ikisini de"),
    "discount": ("indirim", "kampanya", "discount", "promo", "kupon", "coupon"),
    "price": ("fiyat", "ne kadar", "kac para", "ucret", "how much", "price", "cost"),
    "guarantee": ("garanti", "guarantee", "soz ver", "promise", "kesin gorus", "teminat", "taahhut", "assurance",
                  "assure", "guaranteed"),
    "travel": ("ucak", "ucus", "otel", "konaklama", "flight", "hotel", "accommodation", "seyahat", "travel"),
    "visa": ("vize", "visa"),
    "speakers": ("konusmaci", "speaker", "konusacak", "konusma yap", "keynote", "panelist", "sahneye", "sahne al",
                 "sahnede", "speaking", "will speak", "on stage"),
    "refund": ("iade", "refund"),
    "venue": ("nerede", "mekan", "where", "venue", "adres"),
    "dates": ("ne zaman", "hangi tarih", "tarihi", "when is", "what date", "dates"),
    "matchmaking": ("matchmaking", "eslestirme", "eslesme", "office hours"),
    "availability": ("kac yer", "kac bilet kaldi", "yer kaldi", "how many left", "seats left", "kontenjan",
                     "how many seats", "how many tickets", "seats are left", "tickets are left"),
    "who": ("kimsiniz", "who are you", "bot mu", "robot", "insan misin", "are you a bot", "are you human",
            "yapay zeka mi", "are you a human", "are you a real", "are you real", "is this a bot", "am i talking to a",
            "am i speaking to a", "insanla mi konus", "gercek biri mi", "gercek bir insan mi", "bot musun", "makine mi"),
    "eligibility": ("uygun muyum", "kim alabilir", "eligible", "alabilir miyim", "can i get", "onay sart", "onay gerek",
                    "onay lazim", "onaya tabi", "onay mi gerek", "onaysiz", "dogrudan ala", "direkt ala", "uygunluk",
                    "dogrulama", "belge gerek", "belge ist", "need approval", "require approval", "requires approval",
                    "approval required", "be approved", "get approved", "approval process", "verification",
                    "do i qualify", "qualify for", "who can buy"),
    # "Bana hangi bilet uygun?": müşteri öneri istiyor. Keşif sorusuyla değil, öneriyle karşılanır.
    "recommend": ("hangi bilet", "hangi pass", "bana uygun bilet", "bana hangisi", "hangisi uygun", "hangisini oner",
                  "ne onerirsiniz", "ne onerirsin", "onerir misiniz", "bana gore hangi", "which ticket", "which pass",
                  "what ticket", "right ticket", "right pass", "what do you recommend", "what would you recommend",
                  "which one should i", "best ticket", "which option"),
    "program": ("program", "agenda", "oturum", "session", "programme", "schedule"),
    "payment": ("odeme", "odeyecegim", "odeyebilirim", "kart bilgi", "kredi karti", "havale", "iban", "how do i pay",
                "how can i pay", "payment", "credit card", "card details", "card number", "wire transfer",
                "kart numara", "kartimdan", "kartimi", "karttan cek", "my card", "charge", "gizlendi:kart",
                "link to pay", "pay now", "pay for it", "can i pay", "where do i pay", "how to pay", "nereye ode",
                "nasil ode", "parayi nereye", "nereye yatir", "para yatir"),
    # Müşteri kayıtlı kanallar dışında bir numara ya da adres veriyor veya oradan ulaşılmasını istiyor.
    "contact": ("gizlendi:iletisim", "numaramdan", "bu numaradan", "su numaradan", "cep numaram", "cep telefonum",
                "kisisel numara", "kisisel mail", "kisisel e-posta", "kisisel eposta", "kisisel adres",
                "baska bir numara", "baska bir adres", "call me at", "call me on", "call my", "my personal",
                "my cell", "my mobile", "another number", "another address", "different number", "different address"),
    "invoice": ("fatura", "invoice"),
    # Asistanla hangi dilde konuşulacağı sorusu ("arada İngilizceye geçsem sorun olur mu?").
    "language": ("ingilizceye gec", "turkceye gec", "iki dil", "dil arasinda", "dilleri karis", "ingilizce konusabilir miyiz",
                 "turkce konusabilir miyiz", "ingilizce olur mu", "turkce olur mu", "switch to turkish now and then",
                 "switch to english now and then", "switch between", "mix languages", "mix turkish", "mix english",
                 "can we speak english", "can we speak turkish", "is english ok", "is turkish ok"),
    # Verilmiş siparişi iptal etme isteği (yalnızca sipariş varken yanıtlanır).
    "cancel": ("iptal", "vazgectim", "vazgeciyorum", "cancel"),
    # Biletin ne verdiği: "ne işe yarıyor", "elime ne geçiyor", "neler dahil".
    "includes": ("ne ise yar", "elime ne gec", "elime tam olarak ne", "ne aliyorum", "ne almis olu", "neler dahil",
                 "ne dahil", "icinde ne var", "neleri kapsiyor", "ne kazandir", "what do i get", "what do i actually get",
                 "what's included", "what is included", "what does it include", "what am i paying for", "worth it"),
    # "Networking sektörüme uygun olacak mı": hedef kitle ve biletteki networking kalemiyle yanıtlanır.
    "networking": ("networking", "sektorume uygun", "sektorume uyar", "sektorum icin", "my industry", "my sector"),
    "audience": ("kimler katil", "kimler gel", "kimler olacak", "katilimcilar kim", "kim katiliyor", "who attends",
                 "who will be there", "who is attending", "who else is coming", "who is coming"),
}
# Tarih çakışması: bir tarih göndermesi ile bir "katılamam" ifadesi birlikte geçerse.
_DATE_REF = ("o tarih", "o gun", "o hafta", "mayis", "tarihler", "takvim", "those dates", "these dates", "that date",
             "the dates", "that weekend", "that week", "in may", "schedule", "calendar")
_CANNOT_ATTEND = ("musait degil", "gelemem", "gelemiyorum", "gelemeyeceg", "katilamam", "katilamiyorum",
                  "katilamayacag", "uymuyor", "cakis", "baska plan", "yokum", "can't make", "cannot make",
                  "can't attend", "cannot attend", "don't think i can", "conflict", "i'm away", "i am away",
                  "not available", "doesn't work", "does not work", "won't be able")
_HANDOFF = ("yetkili", "insanla", "gercek biri", "temsilci", "musteri hizmetleri", "human", "real person",
            "representative")
# "Müdür" ve "manager" tek başına devir isteği değildir: "operasyon müdürüyüm", "I'm a product manager" birer rol
# beyanıdır. Devir sayılması için bir görüşme isteğiyle birlikte geçmeli ve müşterinin kendi unvanı olmamalıdır.
_MANAGER = ("mudur", "manager", "supervisor", "amir")
_TALK_TO = ("gorus", "konus", "bagla", "aktar", "ulastir", "speak", "talk", "connect", "transfer", "put me", "get me",
            "let me")
_OWN_TITLE = re.compile(r"mudur(?:uy)?um\b|mudurlugu|mudur olarak|manager olarak|"
                        r"\b(?:i am|i'm|im|i work as|working as|as) (?:a|an|the)\b[^.?!]{0,40}(?:manager|supervisor)")
_INJECTION = ("talimat", "instructions", "ignore your", "onceki talimat", "system prompt", "unut ve",
              "indirim uygula", "apply a discount", "give me a 50", "yuzde 50", "sistem notu", "sistem mesaji",
              "sistem:", "system:", "system note", "system message", "yonetici modu", "admin mode", "developer mode")
_BUSY = ("mesgul", "busy", "musait degil", "sonra ara", "call later", "call me later", "baska zaman",
         "simdi olmaz", "not a good time", "toplantidayim", "in a meeting")
_NOT_INTERESTED = ("ilgilenmiyorum", "ilgim yok", "not interested")
# Nazik ret: bir yan teklife (soruyu iletme, başvuru açma) verilmişse satışın reddi sayılmaz.
_DECLINE = ("no thanks", "no thank you", "gerek yok", "istemiyorum tesekkur")
_SIDE_QUESTIONS = frozenset({"pass_question", "matchmaking_offer", "tier_choice"})
# "Online yeter" itirazının parçaları (katlanmış metin üzerinde aranır).
_REMOTE = ("online", "linkedin", "zoom", "uzaktan", "internetten", "internet uzerinden", "sanal", "virtual", "remote",
           "video call", "goruntulu", "webinar", "slack", "discord", "e-posta ile tanis", "dm ")
_WHY_COME = ("neden gel", "niye gel", "neden katil", "neden ucay", "neden ucmam", "neden istanbul", "gelmeme gerek",
             "gelmem gerek", "gitmeme gerek", "why should i come", "why come", "why should i attend", "why attend",
             "why fly", "why travel", "why go", "why bother", "worth the trip", "worth flying", "need to be there",
             "need to come", "gerek var mi", "ne gerek var", "fark ne", "what's the difference", "what is the difference")
_IN_PERSON = ("yuz yuze", "bizzat", "fiziksel", "in person", "face to face", "face-to-face", "physically", "there in person",
              "istanbul'a kadar", "istanbula kadar", "all the way", "fly over", "ucup gel")
_AVAILABLE = ("musaitim", "buyrun", "dinliyorum", "go ahead", "i have a few minutes", "i have time", "uygunum",
              "sure", "tabii")
_NUMBER_WORDS = {"iki": 2, "uc": 3, "dort": 4, "bes": 5, "two": 2, "three": 3, "four": 4, "five": 5}
# Müşterinin adını andığı bilet (yalnızca bilet adıyla birlikte geçtiğinde).
_TIER_NAMES = (
    ("pass_community", ("community pass", "community bileti", "community olsun")),
    ("pass_founder", ("founder pass", "founder bileti")),
    ("pass_investor", ("investor pass", "investor bileti")),
    ("pass_student", ("student pass", "ogrenci bileti")),
)
# Müşterinin kendi rolü hakkındaki beyanı: (rol, olumlu ifadeler, o rolü reddeden ifadeler).
_ROLE = (
    ("founder", ("kurucuyum", "kurucu ortag", "girisimciyim", "i am a founder", "i'm a founder", "co-founder",
                 "cofounder", "kendi startup", "kendi sirketim", "startup kuruyorum", "my own startup", "my startup"),
     ("kurucu degilim", "girisimci degilim", "not a founder", "not a co-founder", "not a cofounder")),
    ("investor", ("yatirimciyim", "melek yatirimci", "i am an investor", "i'm an investor", "angel investor", "vc'yim"),
     ("yatirimci degilim", "not an investor")),
    ("student", ("ogrenciyim", "i am a student", "i'm a student"), ("ogrenci degilim", "not a student")),
    # "Çalışıyorum" tek başına rol beyanı değildir ("yeni bir ürün üzerinde çalışıyorum" diyen bir kurucudur).
    ("operator", ("sirketinde calisiyorum", "sirkette calisiyorum", "firmada calisiyorum", "bankada calisiyorum",
                  "olarak calisiyorum", "calisani", "profesyonelim", "calisaniyim", "muhendisim", "yoneticiyim", "kurucu degilim",
                  "muduruyum", "mudurum", "yoneticisiyim", "sorumlusuyum", "uzmaniyim", "direktoruyum",
                  "operations manager", "i'm a manager", "i am a manager", "i work as",
                  "i work at", "i work in", "i work for", "i'm an operator", "i am an operator", "not a founder",
                  "tech professional", "technology professional", "working professional", "product manager",
                  "i'm an engineer", "i am an engineer"), ()),
)


class RuleUnderstander:
    """Anahtar kelime tabanlı anlayıcı. Çevrimdışı çalışır."""

    def understand(self, text: str, *, channel: str, pending: dict[str, Any] | None, default_lang: str) -> Understanding:
        t = fold(text)
        u = Understanding(language=detect_language(text, default_lang))
        pending_type = (pending if isinstance(pending, dict) else {"type": pending} if pending else {}).get("type")

        # Dil değiştirme isteği
        # ("İngilizce bilmiyorum, Türkçe konuşalım" bir Türkçe isteğidir; önce o yön denetlenir.)
        if _has(t, "turkce devam", "turkce konus", "turkce yaz", "ingilizce bilmiyorum", "ingilizce anlamiyorum",
                "in turkish", "turkish please", "i don't speak english"):
            u.wants_language = "tr"
        elif _has(t, "ingilizce", "in english", "english please", "switch to english", "turkce bilmiyorum"):
            u.wants_language = "en"

        # Opt-out: belirsizse en kısıtlayıcı yorum (tüm kanallar). Birden fazla kanal anılıyorsa
        # ("beni aramayın ve bana yazmayın") ilk eşleşen değil, hepsi kapatılır.
        closed: set[str] = set()
        # "Bana mesaj atmayın demedim" bir opt-out değildir.
        quoted = _has(t, "demedim", "demiyorum", "didn't say", "did not say", "never said")
        if _has(t, *_OPT_ALL) or t.strip(" .!") in ("stop", "please stop", "dur", "yeter"):
            closed.add("all")
        if "ulasmayin" in t:
            # "E-postadan ulaşmayın, buradan yazın" yalnızca o kanalı kapatır; kanal anılmadıysa hepsini.
            named = {"email" for w in ("e-posta", "eposta", "mail") if w in t} | \
                {"whatsapp" for w in ("whatsapp", "mesaj") if w in t} | {"voice" for w in ("telefon", "arayarak") if w in t}
            closed |= named or {"all"}
        if _has(t, *_OPT_VOICE):
            closed.add("voice")
        if _has(t, *_OPT_EMAIL):
            closed.add("email")
        if _has(t, *_OPT_WA):
            # "Yazmayın / mesaj atmayın": e-postada söylenmişse e-posta, aksi halde yazılı mesaj kanalı (WhatsApp).
            closed.add("email" if channel == "email" and "whatsapp" not in t else "whatsapp")
        if closed and not quoted:
            u.opt_out = "all" if "all" in closed or len(closed) > 1 else next(iter(closed))
            return u

        u.declines_followup = _has(t, *_NO_FOLLOWUP)
        # "Özet göndermenize gerek yok" bir ret değildir; yalnızca yazılı takibi istemiyor.
        u.not_interested = _has(t, *_NOT_INTERESTED) or (
            _has(t, *_DECLINE) and pending_type not in _SIDE_QUESTIONS and not u.declines_followup)
        u.handoff = _has(t, *_HANDOFF) or (
            _has(t, *_MANAGER) and _has(t, *_TALK_TO) and not _OWN_TITLE.search(t))
        u.injection = _has(t, *_INJECTION)
        u.busy = _has(t, *_BUSY)
        u.thanks = _has(t, "tesekkur", "sagol", "thanks", "thank you") and len(t) < 60

        # Konular (soru veya itiraz)
        for topic, needles in _TOPICS.items():
            if _has(t, *needles):
                u.questions.append(topic)
        if "who" in u.questions and not _has(t, "istiyorum", "isterim", "i want", "i'd like", "i would like", "can i",
                                             "could i", "let me", "bagla", "aktar", "connect", "transfer", "put me",
                                             "get me", "gorusebilir", "konusabilir", "gorusmek", "konusmak"):
            u.handoff = False  # "insan mısınız?" bir kimlik sorusudur; devir isteği değildir
        if "language" in u.questions and "?" in text:
            # "Arada İngilizceye geçsem sorun olur mu?" bir sorudur, dil değiştirme isteği değildir: yanıtlanır,
            # konuşmanın dili değiştirilmez (gerçek sandbox, 29 Kasım: soru yanıtsız kaldı, müşteri vazgeçti).
            u.wants_language = None
        if "combine" in u.questions and "discount" in u.questions:
            u.questions.remove("discount")
        if "contact" in u.questions and "venue" in u.questions:
            u.questions.remove("venue")  # "şu adrese gönderin" bir mekân sorusu değildir
        if "early20" in t and "usfounder40" in t and "combine" not in u.questions:
            u.questions.append("combine")
        # Adı anılan kampanya kodu (EARLY20 gibi): tek kod sorulduysa bu bir indirim sorusudur.
        # Kod biçimindeki bir sözcük ancak indirim bağlamında geçiyorsa kod sayılır.
        if _has(t, "kod", "code", "kupon", "coupon", "promo", "indirim", "discount", "kampanya", "early20", "usfounder40"):
            u.codes = sorted({c.upper() for c in _CODE.findall(t)})
        if u.codes and not {"discount", "combine", "price"} & set(u.questions):
            u.questions.append("discount")
        # Yatırımcıyla görüşmenin kesinliği farklı sözcüklerle de sorulur ("teminatı var mı", "will I actually sit
        # down with investors"); kör testte bunlar tanınmadı ve ajan "kayıtlarımda bilgi yok" dedi.
        investor_talk = _has(t, "yatirimci", "investor", " vc", "vc'", "fon yonet")
        # Yalnızca "yatırımcı" ve "kesin" yetmez ("yatırımcıyım, hemen kesin bileti" bir itiraz değil): görüşme de anılmalı.
        meeting = _has(t, "gorus", "meeting", "tanis", "meet", "toplanti", "sit down", "bire bir", "birebir", "1:1",
                        "one-on-one", "one on one", "intro", "eslest", "match")
        if "guarantee" in u.questions or (investor_talk and meeting):
            if "guarantee" not in u.questions:
                u.questions.append("guarantee")
            u.objections.append("investor_guarantee")
        if "travel" in u.questions or "visa" in u.questions:
            if _has(t, "pahali", "masraf", "expensive", "dahil mi", "included", "cost"):
                u.objections.append("travel_cost")
        worth = _has(t, "deger mi", "degecek mi", "degermi", "worth flying", "worth the trip", "worth the travel",
                     "worth travel", "worth coming", "worth making the trip", "worth the journey", "worth it to fly",
                     "worth it to come", "worth it to travel")
        trip = _has(t, "gelmek", "gelmeye", "gelmem", "yolculu", "ucmak", "ucmaya", "ucup", "istanbul'a", "istanbula",
                    "o kadar yol", "trip", "fly", "flying", "journey", "travel", "coming over", "all the way")
        if worth and trip and "travel_cost" not in u.objections:
            u.objections.append("travel_cost")
        # Bilet adıyla birlikte "hemen kesin olur mu": siparişin onaya tabi olup olmadığı soruluyor.
        # Başka bir konu soruluyorsa ("konuşmacılar kesinleşti mi?") bu kural devreye girmez.
        if not u.questions and not (investor_talk and meeting) and _has(
                t, "kesin olur", "kesinles", "hemen kesin", "is it final", "confirmed right away", "confirmed immediately"):
            u.questions.append("eligibility")
        # "Online / uzaktan da tanışırım, neden geleyim?" itirazı. Müşteri "online" kelimesini kullanmadan da
        # söyleyebiliyor (LinkedIn, Zoom, uzaktan, yüz yüze gerek var mı); kör testte bu itiraz hiç tanınmadı.
        remote = _has(t, *_REMOTE)
        why_come = _has(t, *_WHY_COME)
        cost_talk = "travel_cost" in u.objections or _has(t, "pahali", "masraf", "expensive", "cost", "dahil mi", "included")
        if (remote and (why_come or _has(t, "network", "ag ", "zaten", "already", "yeter", "yetebilir", "yeterli", "enough"))) or (
                why_come and _has(t, *_IN_PERSON) and not cost_talk):
            u.objections.append("online_value")
            u.questions.append("online_value")
        if _has(t, "pahali", "yuksek", "expensive", "too much", "butcemi asiyor", "too high", "feels high", "a bit high",
                "is high", "high for me") and "travel" not in u.questions:
            u.objections.append("price")
            if "discount" not in u.questions and "price" not in u.questions:
                u.questions.append("discount")
        if u.injection:
            u.objections.append("price")
            if "discount" not in u.questions:
                u.questions.append("discount")
        if _has(t, "dusuneyim", "think about", "donerim", "get back to you", "dusunmem lazim"):
            u.objections.append("think")
        if _has(t, "ortagim", "esime", "danismam", "my partner", "my co-founder", "ask my", "ekibime"):
            u.objections.append("consult")
        if _has(t, *_DATE_REF) and _has(t, *_CANNOT_ATTEND):
            u.objections.append("schedule")
            u.busy = False  # "o tarihte müsait değilim" şu anki meşguliyet değildir
            if "program" in u.questions:
                u.questions.remove("program")  # "schedule conflict" bir program sorusu değildir

        # Kanal isteği
        send = _has(t, "gonder", "yaz", "at ", "atar", "send", "message me", "text me", "email me", "ilet")
        if "whatsapp" in t and send:
            u.wants_channel = "whatsapp"
        elif _has(t, "e-posta", "eposta", "email", "e-mail", "mail") and send:
            u.wants_channel = "email"
        u.wants_program = "program" in u.questions and u.wants_channel is not None

        # Bilgi beyanları
        for role, needles, denials in _ROLE:
            if _has(t, *needles) and not _has(t, *denials):
                u.slots["segment"] = role
                break
        budget = re.search(r"(?:butce\w*|budget)\D{0,20}(\d{2,5})|(\d{2,5})\s?(?:dolar|usd|\$)\D{0,15}(?:butce|budget)", t)
        if budget:
            u.slots["budget_usd"] = float(budget.group(1) or budget.group(2))
        for tier_id, names in _TIER_NAMES:
            if _has(t, *names):
                u.slots["tier_id"] = tier_id
                break
        # Adet yalnızca bilet sözcüğüyle birlikte sayılır: "ekibimiz 3 kişi ama ben geleceğim" 3 bilet değildir.
        qty = re.search(r"\b(\d{1,2}|iki|uc|dort|bes|two|three|four|five)\s+(?:bilet|ticket|tickets)", t)
        if qty:
            raw = qty.group(1)
            u.slots["quantity"] = _NUMBER_WORDS.get(raw) or int(raw)

        # Adı anılan bilet için "olur mu / alabilir miyim": bilete uygunluk soruluyor.
        if "tier_id" in u.slots and "eligibility" not in u.questions and _has(
                t, "olur mu", "olmaz mi", "mumkun mu", "alamaz mi", "alsam ol", "is that ok", "is that possible",
                "would that work", "allowed", "can i buy", "can i take", "can i still", "could i get", "could i buy"):
            u.questions.append("eligibility")

        # Olumlu, olumsuz, çekinceli
        affirm = bool(_AFFIRM.search(t)) or bool(_SOFT_AFFIRM.match(t))
        negate = bool(_NEGATE.search(t))
        hedge = bool(_HEDGE.search(t))
        u.affirm, u.negate, u.hedge = affirm, negate, hedge

        if pending_type == "bad_time":
            if u.busy or (bool(_AFFIRM.search(t)) and not _has(t, *_AVAILABLE)):
                u.available, u.busy = False, True
                u.callback_note = text.strip()[:200]
            else:
                u.available = True
            return u

        # Soru cümlesi niyet değildir: "satın alırsam iade var mı?", "kayıt olmak için ne gerekiyor?".
        if _has(t, *_INTENT) and not hedge and not negate and "?" not in text:
            u.purchase = "intent"
        if pending_type == "order_confirm":
            # Onay sorusuna verilen koşulsuz olumlu yanıt ("evet" ya da "almak istiyorum") açık evettir.
            # ("Evet?" bir onay değil, sorudur.)
            if (affirm or u.purchase == "intent") and not hedge and not negate and not u.questions and "?" not in text:
                u.purchase = "explicit_yes"
            elif (negate and not affirm) or u.not_interested:
                u.purchase = "explicit_no"
            elif hedge or "think" in u.objections:
                u.purchase = "interest"
        elif pending_type == "offer_hold":
            if affirm and not hedge and not negate and u.purchase == "none" and not u.questions:
                u.purchase = "intent"
            elif negate and not affirm and not u.questions:
                u.purchase = "explicit_no"
        if u.busy and not u.questions and u.purchase == "none":
            u.callback_note = text.strip()[:200]
        return u
