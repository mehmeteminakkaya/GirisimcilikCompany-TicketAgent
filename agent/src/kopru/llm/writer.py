"""Yanıtı müşterinin sorusuna göre toparlayan isteğe bağlı yazım katmanı (varsayılan: KAPALI).

Şablonlar doğru ama kalıp yanıt üretir: müşterinin tam sorduğu şeyi karşılamayan ya da araya ilgisiz bir
cümle koyan yanıtlar çıkar. Bu katman şablon metnini ("taslak") ve müşterinin son mesajını modele verir;
model taslağı toparlar. Güvenlik, modele güvenmeye değil koda dayanır:

- Taslaktaki **kilitli cümleler** (rakam, tutar, kampanya kodu, soru ya da kural içeren her cümle) sonuçta
  harfi harfine bulunmak zorundadır.
- Sonuçtaki her cümle ya taslaktan birebir alınmıştır ya da en çok iki "serbest" cümleden biridir; serbest
  cümle rakam, kod, soru, söz, işlem ya da kural iddiası taşıyamaz (``free_sentence_ok``).
- Sonuç doğrulayıcıdan ve uzunluk sınırından geçmelidir.

Herhangi biri tutmazsa modelin metni atılır ve şablon olduğu gibi gönderilir. Bu yüzden katman açıkken de
fiyat, bilet, onay ve kural cümleleri şablondakiyle aynıdır.
"""

from __future__ import annotations

import json
import re
from typing import Any

from ..textutil import detect_language, fold, sentences

_CODE = re.compile(r"\b[A-Z]{4,}\d{2,}\b")
# Bu kökleri içeren taslak cümlesi kilitlidir: model onu değiştiremez, yalnızca olduğu gibi kullanır.
_LOCK = ("garanti", "guarantee", "dahil", "includ", "onay", "approv", "confirm", "siparis", "order", "odeme", "payment",
         "kart", "card", "iade", "refund", "indirim", "discount", "kampanya", "campaign", "uygunluk", "eligib",
         "basvuru", "applic", "yapay zeka", " ai ", "kayitli", "on record", "iptal", "cancel", "ayir", "reserv",
         "ekibe", "the team", "kayitlarimda", "my records", "dogrulama", "verif")
# Serbest cümlede bulunamayacak kökler (modelin eklediği bağlayıcı cümle bilgi ya da söz taşıyamaz).
_FREE_BANNED = ("garanti", "guarantee", "promise", "soz ver", "dahil", "includ", "indirim", "discount", "ucretsiz", "free",
                "bedava", "kesin", "definitely", "certain", "siparis", "order", "onay", "confirm", "approv", "odeme",
                "payment", "ayir", "reserv", "iade", "refund", "hemen", "hurry", "insan", "human", "will ", "'ll",
                "going to", "ecek", "acak", "pass", "http", "www", "@", "var.", "mevcut", "available", "there is",
                "there are", "evet", "yes",
                "saglan", "bizden", "karsil", "kestim", "tamam", "secured", "on us", "cikar", "geri al", "kat", "every ",
                "her ", "kisiyim", "person", "dolar", "dollar", " tl", "lira", "euro", "meet", "tanis", "rezerv",
                "bilet", "ticket", "fiyat", "price", "vize", "visa", "para", "money", "yarin", "tomorrow", "bugun",
                "today", "masraf", "konakla", "ayarl", "aldim", "yazdim", "liste", "all set", "arrange", "hallet")
_MARKERS = ("anliyorum", "anlasil", "yerinde", "dogal", "hakli", "makul", "normal", "onemli bir", "understand",
            "makes sense", "fair", "reasonable", "good point", "natural", "understandable", "valid")
# Serbest cümlenin "bu konuda bilgim yok" demesine izin veren kalıplar (olumlu bir bilgi iddiası değildir).
_NOT_KNOWN = ("kayitlarimda bilgi yok", "kayitlarimda yok", "bilgim yok", "not in my records", "no information on",
              "do not have information", "don't have information")

SCHEMA: dict[str, Any] = {"type": "object", "additionalProperties": False, "required": ["text"],
                          "properties": {"text": {"type": "string"}}}

SYSTEM = """Bir etkinlik bileti satış asistanının yanıtını son haline getiriyorsun. Sana müşterinin son mesajı ve \
asistanın TASLAK yanıtı verilir. Taslaktaki bilgiler doğrudur ve kullanabileceğin TEK bilgi kaynağıdır.

Görevin taslağı müşterinin mesajına göre toparlamak:
- [KİLİT] ile başlayan cümleleri sonuçta HARFİ HARFİNE ve birer kez kullan (etiketi yazma). Onları değiştirme, \
kısaltma, birleştirme ya da çıkarma.
- Kilitli olmayan cümlelerden müşterinin mesajıyla ilgisi olmayanları çıkarabilirsin; kalanları olduğu gibi kullan.
- Sırayı değiştirebilirsin: önce müşterinin sorduğu şeyin yanıtı, soru cümlesi en sonda.
- En çok İKİ kısa cümle ekleyebilirsin: biri müşterinin söylediğini anladığını gösteren bir bağlama cümlesi; \
diğeri, müşteri taslakta hiç yanıtı olmayan bir şey sorduysa, O KONUDA kayıtlarında bilgi olmadığını söyleyen \
cümle (örnek: "Otopark konusunda kayıtlarımda bilgi yok."). Eklediğin cümlede rakam, fiyat, isim, tarih, söz, \
vaat, gelecek zaman ya da soru OLAMAZ; var/yok diye bilgi veremezsin.
- Taslakta olmayan hiçbir bilgiyi ekleme. Emin değilsen taslağı aynen döndür.
- Müşterinin diliyle, "siz" hitabıyla yaz. Sesli kanalda satır sonu ve madde işareti kullanma."""


def locked(sentence: str) -> bool:
    folded = f" {fold(sentence)} "
    return (any(ch.isdigit() for ch in sentence) or "$" in sentence or "?" in sentence or bool(_CODE.search(sentence))
            or any(k in folded for k in _LOCK))


def free_sentence_ok(sentence: str, lang: str) -> bool:
    """Modelin eklediği cümle kullanılabilir mi? Kuşkuda reddedilir."""
    s = sentence.strip()
    folded = fold(s)
    if not 8 <= len(s) <= 160 or s[-1] not in ".!" or "\n" in s:
        return False
    if any(ch.isdigit() for ch in s) or "?" in s or "$" in s or _CODE.search(s):
        return False
    if any(k in folded for k in _NOT_KNOWN):  # "X konusunda kayıtlarımda bilgi yok": başka iddia içermemeli
        rest = folded
        for k in _NOT_KNOWN:
            rest = rest.replace(k, "")
        return not any(b in rest for b in _FREE_BANNED)
    if any(b in folded for b in _FREE_BANNED) or "kayit" in folded or "record" in folded:
        return False
    if not any(m in folded for m in _MARKERS):  # bağlama cümlesi bir "anlama" ifadesi taşımalı
        return False
    return detect_language(s, lang) == lang


def accept(draft: str, text: str, lang: str) -> bool:
    """Modelin metni taslağın yerine geçebilir mi? Yalnızca yapı denetimi; doğrulayıcı ayrıca çalışır."""
    text = text.strip()
    if not text or text == draft:
        return False
    old, new = sentences(draft), sentences(text)
    if any(s not in new for s in old if locked(s)):
        return False  # kilitli cümlelerden biri değişmiş ya da atılmış
    if len(new) != len(set(new)) or text.count("?") != draft.count("?"):
        return False
    extra = [s for s in new if s not in old]
    return len(extra) <= 2 and all(free_sentence_ok(s, lang) for s in extra)


class ClaudeWriter:
    """Taslağı modele toparlatır. Hata, süre aşımı ya da geçersiz çıktı durumunda ``None`` döner."""

    def __init__(self, api_key: str, model: str = "claude-fable-5-2", effort: str = "low",
                 timeout: float = 20.0, client: Any | None = None) -> None:
        if client is None:
            import anthropic  # yalnızca katman açıkken gerekir

            client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=0)
        self.client, self.model, self.effort = client, model, effort
        self.calls = self.failures = self.input_tokens = self.output_tokens = 0

    def rewrite(self, *, customer: str, draft: str, lang: str, channel: str) -> str | None:
        marked = "\n".join(("[KİLİT] " if locked(s) else "") + s for s in sentences(draft))
        self.calls += 1
        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=1500, system=SYSTEM,
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": (
                    f"kanal: {channel}\ndil: {lang}\n<musteri_mesaji>\n{customer[:1500]}\n</musteri_mesaji>\n"
                    f"<taslak>\n{marked}\n</taslak>")}],
            )
            usage = getattr(response, "usage", None)
            self.input_tokens += getattr(usage, "input_tokens", 0) or 0
            self.output_tokens += getattr(usage, "output_tokens", 0) or 0
            return str(json.loads(next(b.text for b in response.content if b.type == "text"))["text"]).strip()
        except Exception:  # noqa: BLE001 - ağ, süre, şema: şablon kullanılır
            self.failures += 1
            return None


def make_writer(settings: Any) -> Any | None:
    """Yalnızca ``KOPRU_LLM_WRITER=1`` ve anahtar varsa bir yazıcı döner; aksi halde katman yoktur."""
    if not getattr(settings, "llm_writer", False) or not getattr(settings, "llm_api_key", ""):
        return None
    return ClaudeWriter(settings.llm_api_key, settings.llm_model)
