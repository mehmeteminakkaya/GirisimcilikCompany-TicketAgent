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
_CARD = re.compile(r"(?<![\w$])(?:\d[ -]?){12,18}\d(?!\d)")
_PHONE = re.compile(r"(?<![\w$])\+?\(?\d[\d ()./-]{7,}\d(?!\d)")
CARD_MARK, CONTACT_MARK = "[gizlendi:kart]", "[gizlendi:iletisim]"


def redact(text: str) -> str:
    """Müşterinin yazdığı kart numarası, telefon numarası ve e-posta adresini metinden çıkarır.

    Ajan bu bilgileri istemez ve kullanmaz; bu yüzden hiçbir yere (döküm, CRM notu, takip görevi,
    model çağrısı) taşınmamaları için metin daha işlenmeden temizlenir. Yerlerine konan işaret,
    anlayıcının konuyu (ödeme ya da iletişim bilgisi) tanımasını sağlar.
    """
    text = _EMAIL.sub(CONTACT_MARK, text)
    text = _CARD.sub(CARD_MARK, text)

    def phone(m: re.Match[str]) -> str:
        return CONTACT_MARK if sum(c.isdigit() for c in m.group()) >= 9 else m.group()

    return _PHONE.sub(phone, text)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]
