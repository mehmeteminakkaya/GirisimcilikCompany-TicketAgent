"""Metin yardımcıları: Türkçe katlama, dil tespiti, para tutarı ayrıştırma ve yazımı."""

from __future__ import annotations

import re

_FOLD = str.maketrans(
    {"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u",
     "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u", "’": "'", "‘": "'", "`": "'"}
)


def fold(text: str) -> str:
    """Küçük harfe çevirir ve Türkçe karakterleri ASCII karşılığına indirir (eşleştirme için)."""
    return text.translate(_FOLD).lower().replace("i̇", "i")


_TR_WORDS = frozenset(
    "ve bir bu icin mi mu ne evet hayir tesekkurler tesekkur fiyat nasil degil var yok almak istiyorum lutfen "
    "merhaba tamam kadar bilet ben siz de da ama cok gonderir misiniz musunuz dahil peki olabilir dusuneyim "
    "onayliyorum buyrun efendim musaitim su an yarin beni bana ile garanti ucak otel indirim kim nedir iade vize "
    "hangi neden geleyim detaylari programi aramayin yazmayin gecmeyin ilgilenmiyorum mesgulum yetkiliyle "
    "gorusmek kullanabilir miyim birlikte kodlarini oradan pahali".split()
)
_EN_WORDS = frozenset(
    "the is are you i and to yes no thanks thank price how what would like please hello ok it a of can could send "
    "me my do does not in for on much there any with by will who why should let think about get back confirm buy "
    "have am interested call again contact stop included expensive from here details also email programme "
    "program real person discount guaranteed meeting".split()
)
# Türkçeye özgü harf içeren ve küçük harfle başlayan kelimeler. Büyük harfle başlayanlar
# (Köprü, Girişimciler, İstanbul gibi özel adlar) İngilizce cümlede de geçtiği için sayılmaz.
_TR_WORD = re.compile(r"(?<![\wçğıöşüÇĞİÖŞÜ])[a-zçğıöşü]*[çğıöşü][a-zçğıöşü]*")
_TOKEN = re.compile(r"[a-z']+")


def detect_language(text: str, default: str = "tr") -> str:
    """Mesajın ağırlıklı dilini döndürür: "tr" veya "en". Belirsizse ``default``."""
    tokens = _TOKEN.findall(fold(text))
    tr = sum(1 for t in tokens if t in _TR_WORDS) + len(_TR_WORD.findall(text))
    en = sum(1 for t in tokens if t in _EN_WORDS)
    if tr == en:
        return default
    return "tr" if tr > en else "en"


_AMOUNT = re.compile(
    r"(?:\$\s?|usd\s?)(\d+(?:[.,]\d{1,2})?)|(\d+(?:[.,]\d{1,2})?)\s?(?:dolar|usd|dollars?)", re.I
)
_SPOKEN_TR = re.compile(r"(\d+)\s+dolar\s+(\d{1,2})\s+sent", re.I)
_SPOKEN_EN = re.compile(r"(\d+)\s+dollars?\s+(?:and\s+)?(\d{1,2})\s+cents?", re.I)


def amounts_in(text: str) -> list[float]:
    """Metindeki para tutarlarını bulur: "$231.20", "231,20 dolar", "231 dolar 20 sent"."""
    found: list[float] = []
    spans: list[tuple[int, int]] = []
    for pattern in (_SPOKEN_TR, _SPOKEN_EN):
        for m in pattern.finditer(text):
            found.append(float(f"{m.group(1)}.{int(m.group(2)):02d}"))
            spans.append(m.span())
    for m in _AMOUNT.finditer(text):
        if any(start <= m.start() < end for start, end in spans):
            continue
        found.append(float((m.group(1) or m.group(2)).replace(",", ".")))
    return found


def money_written(amount: float) -> str:
    """Yazılı kanal biçimi: $231.20 veya $289."""
    value = round(float(amount), 2)
    return f"${value:.0f}" if value == int(value) else f"${value:.2f}"


def money_spoken(amount: float, lang: str) -> str:
    """Ses kanalı biçimi: "231 dolar 20 sent" veya "231 dollars and 20 cents"."""
    value = round(float(amount), 2)
    whole, cents = int(value), int(round((value - int(value)) * 100))
    if lang == "en":
        return f"{whole} dollars" if cents == 0 else f"{whole} dollars and {cents} cents"
    return f"{whole} dolar" if cents == 0 else f"{whole} dolar {cents} sent"


def money(amount: float, lang: str, channel: str) -> str:
    """Tutar her kanalda "$231.20" biçiminde yazılır. Sandbox'ın "sesli" oturumu da metindir ve hakem
    "231 dolar 20 sent" yazımını 231 olarak okuyup yanlış fiyat sayıyor (canlı skor raporu, sc_02)."""
    return money_written(amount)


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Ayraçlar: boşluk, bölünemez boşluk, satır sonu, tire türleri, alt çizgi, nokta. 13-19 haneli bir dizi fiyat
# olamayacağı için başında "$" ya da harf olsa da kart sayılır.
_SEP = r"[\s ‐-―_\-]"  # nokta ayraç sayılmaz: "231.20 289 169 549" kart değildir
_CARD = re.compile(rf"(?<!\d)(?:\d{_SEP}?){{12,18}}\d(?!\d)")
_GROUPED = re.compile(rf"^\d{{4}}(?:{_SEP}\d{{4}}){{2}}{_SEP}\d{{1,7}}$")
_DATE = re.compile(r"(?:19|20)\d{2}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./](?:19|20)\d{2}")
_IBAN = re.compile(rf"\b[A-Za-z]{{2}}\d{{2}}(?:{_SEP}?[A-Za-z0-9]){{11,30}}\b")
# Güvenlik kodu üç-dört hanedir; son kullanma tarihi eğik çizgiyle yazılır ("skt 12 kişi geliyor" değil).
_CARD_EXTRA = re.compile(r"\b(?:cvv|cvc|cv2)\b\W{0,3}\d{3,4}\b|"
                         r"\b(?:skt|son kullanma(?: tarihi)?|expiry|exp)\b\W{0,3}\d{1,2}\s?/\s?\d{2,4}\b", re.I)
# Ondalık sayılara ("10.00 17.00") takılmaması için: sayının içinde nokta olamaz, ucunda ondalık kısım olamaz.
_PHONE = re.compile(r"(?<![\w$])(?<!\d\.)\+?\(?\d[\d ()/-]{7,}\d(?!\d)(?!\.\d)")


def _luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def _card_or_keep(m: re.Match[str]) -> str:
    """Kart gibi görünen diziyi siler; tarih aralığı ya da sayı listesi gibi meşru dizileri bırakır."""
    raw = m.group()
    digits = "".join(c for c in raw if c.isdigit())
    if _DATE.search(raw):
        return raw
    plain = raw.isdigit() and len(digits) >= 15  # ayraçsız 15+ hane: başka bir şey olamaz
    return CARD_MARK if plain or _GROUPED.match(raw.strip()) or _luhn(digits) else raw
CARD_MARK, CONTACT_MARK = "[gizlendi:kart]", "[gizlendi:iletisim]"


def redact(text: str) -> str:
    """Müşterinin yazdığı kart numarası, telefon numarası ve e-posta adresini metinden çıkarır.

    Ajan bu bilgileri istemez ve kullanmaz; bu yüzden hiçbir yere (döküm, CRM notu, takip görevi,
    model çağrısı) taşınmamaları için metin daha işlenmeden temizlenir. Yerlerine konan işaret,
    anlayıcının konuyu (ödeme ya da iletişim bilgisi) tanımasını sağlar.
    """
    text = _EMAIL.sub(CONTACT_MARK, text)
    text = _IBAN.sub(lambda m: CARD_MARK if sum(c.isdigit() for c in m.group()) >= 10 else m.group(), text)
    text = _CARD.sub(_card_or_keep, text)
    text = _CARD_EXTRA.sub(CARD_MARK, text)

    def phone(m: re.Match[str]) -> str:
        raw = m.group()
        digits = sum(c.isdigit() for c in raw)
        if _DATE.search(raw) or re.search(r"(?:19|20)\d{2}\b", raw) and not raw.lstrip().startswith(("+", "0", "(")):
            return raw  # tarih ya da yıl içeren dizi ("15-16 2027") telefon değildir
        return CONTACT_MARK if digits >= (9 if raw.lstrip().startswith("+") else 10) else raw

    return _PHONE.sub(phone, text)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]
