# Köprü: ajan kodu

Global Connect satış ajanının kodu. Tasarım [plan/PLAN.md](../plan/PLAN.md) ve eklerinde; güncel durum [docs/DURUM.md](../docs/DURUM.md) dosyasında.

## Çevrimdışı kilit

Varsayılan durumda bu kod **gerçek sandbox'a hiçbir istek atamaz**:

- İstemci, `KOPRU_ALLOW_REAL_SANDBOX=1` ve `SANDBOX_API_KEY` birlikte tanımlı değilse gerçek adrese bağlanmayı reddeder.
- İstemci yalnızca tek bir host'a istek atabilir; başka her adres engellenir.
- Testlerde gerçek ağ bağlantısı soket düzeyinde yasaktır.
- Geliştirme, sandbox'ın bellek içinde çalışan sahte kopyasına (`fake_sandbox/`) karşı yapılır.

## Kurulum ve testler

Python 3.11 veya üstü gerekir.

```powershell
cd agent
pip install -e ".[dev,llm]"
python -m pytest -q
```

`dev` pytest'i, `llm` Claude istemcisini (`anthropic`) kurar. Testler ve çevrimdışı araçlar `llm` olmadan da
çalışır; o durumda ajan kural tabanlı anlayıcıyı kullanır ve bunu açıkça yazar. Gerçek sandbox ve Claude için
`agent/.env.example` dosyası `agent/.env` olarak kopyalanıp doldurulur. Takım kılavuzu PDF'ini yeniden üretmek
için ayrıca `pip install reportlab` gerekir (`python docs/kaynak/kilavuz_pdf.py`, depo kökünden).

## Bir konuşmayı çevrimdışı izlemek

```powershell
python evals/transcript.py lead_014 objections=investor_guarantee,travel_cost buy_channel=whatsapp wants_email_program=1
```

Yapay müşterinin davranışı `fake_sandbox/customers.py` içindeki `BuyerScript` alanlarıyla belirlenir: `language` (tr, en, mixed; boşsa lead'in CRM'deki tercih dili), `objections`, `buy_channel`, `opt_out_after`, `not_interested`, `busy`, `wants_human`, `ambiguous_first`, `never_buys`, `injection`, `quantity`, `accept_fallback`, `stated_role`, `schedule_ok`.

`objections` listesine yazılabilecek sorular ve itirazlar: `investor_guarantee`, `travel_cost`, `online_value`, `price`, `combine`, `us_code`, `speakers`, `refund`, `visa`, `payment`, `invoice`, `audience`, `availability`, `schedule`, `unknown`, `matchmaking_request`.

## Yanıt biçimleri

Sahte sandbox aynı veriyi üç biçimde üretebilir: `site` (sitenin veri biçimi; varsayılan), `docs` (API dokümanındaki örneklerin biçimi) ve `lean` (gerçek sandbox'ın 28 Kasım 2026 akşamından beri döndürdüğü yalın lead kaydı; izin ve aşama yalnızca run durumunda). Ajan gelen kaydı `src/kopru/sandbox/normalize.py` ile tek biçime çevirir. Senaryo testleri ilk ikisinde, `tests/test_lean_leads.py` üçüncüsünde koşar; dökümde biçimi seçmek için:

```powershell
python evals/transcript.py lead_004 stated_role=operator dialect=docs
```

## Klasörler

| Yol | İçerik |
|---|---|
| `src/kopru/sandbox/` | API istemcisi: çevrimdışı kilit, tek host kuralı, yeniden deneme, hız sınırı; yanıtları tek biçime çeviren `normalize.py` |
| `src/kopru/runtime/` | Ajan (run izleyici, olay okuyucu, lead denetleyicisi), konuşma motoru, giden kutusu, yerel depo |
| `src/kopru/domain/` | Bağlam kaydı, karar motoru, hamle maskesi, ticaret akışları, idempotency anahtarları |
| `src/kopru/kb/` | Bilgi bankası (sunucudan çekilen etkinlik verisi) |
| `src/kopru/llm/` | Müşteriyi anlama (kurallar ve Claude), Türkçe/İngilizce şablonlar, kapalı duran yazım katmanı |
| `src/kopru/guard/` | Doğrulayıcı: giden her metni 15 kurala karşı denetler |
| `fake_sandbox/` | Sahte sandbox, seed, üç yanıt biçimi (`dialects.py`), script'li yapay müşteriler, hata enjeksiyonu |
| `evals/` | Çevrimdışı: `scorecard.py` (1.000 müşteri), `reliability.py` (8 koşul), `replay.py`, `transcript.py`, `report.py`. Claude API'si kullanan: `llm_check.py`, `adversarial.py`. Gerçek sandbox'a giden (yalnızca izinle): `live_*.py` |
| `tests/` | Birim, sözleşme, senaryo, kaos, zor müşteri, denetim bulgusu ve politika konuşması testleri |

## Komut satırı

```powershell
python run.py doctor
```

`doctor` ayarları ve kilidin durumunu gösterir, ağa çıkmaz. `run` komutu gerçek sandbox'a bağlanır ve kilit açıkken çalışmaz.
