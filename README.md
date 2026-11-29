# Köprü: Global Connect bilet satış ajanı

Takım MDCB. Global Connect Diaspora AI Sales Challenge için geliştirilen outbound satış ajanı. Köprü,
organizatörün sandbox API'si üzerinden sentetik müşterileri sanal sesli oturumda arar, sanal WhatsApp ve
e-postayla takip eder, CRM'i günceller, teklif alır, yer ayırır ve sipariş açar.

> Kırmızı çizgi: sandbox dışına hiçbir istek gönderilmez ve gerçek kişisel veri kullanılmaz. Gerçek sandbox'a
> bağlanmak da kod düzeyinde kilitlidir; kilit yalnızca `agent/.env` içindeki açık ayarla açılır.

## Sonuç

| Ölçüm | Sonuç |
|---|---|
| Gerçek sandbox, 10 açık senaryo (Agent Testing Lab) | İlk koşu 6/10; düzeltmelerden sonra dört ayrı sıfırlamada 10/10 |
| Çevrimdışı testler | 742 geçiyor |
| 1.000 yapay müşterili karne | Kural ihlali 0, kaçan satış 0 |
| Aynı görev 8 farklı koşulda, 200 görev | Hepsi geçiyor |

Rakamların kaynağı, nasıl yeniden üretilecekleri ve ölçülmemiş olanlar: [docs/KANIT.md](docs/KANIT.md).
Skor kayıtları: [docs/skor-kayitlari.md](docs/skor-kayitlari.md).

## Nasıl çalışır (üç cümle)

Kod karar verir, model anlar: Claude müşterinin mesajını sabit bir şemaya çevirir, hangi adımın atılacağına
kod karar verir, fiyat ve kural cümlelerini şablonlar yazar. Her tutar sunucunun teklifinden gelir ve giden
her metin gönderilmeden önce doğrulayıcıdan geçer. Her yan etkinin adımdan türeyen bir idempotency anahtarı
vardır; yanıt kaybolsa da süreç ortada ölse de tek sipariş açılır.

Ayrıntı: [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md) (jüri için tek sayfa) ve
[docs/Kopru-nasil-calisir.pdf](docs/Kopru-nasil-calisir.pdf) (takım kılavuzu).

## Teslimler

| Beklenen | Nerede |
|---|---|
| Çalışan ürün ve kısa canlı demo | [agent/](agent/README.md), demo akışı [docs/DEMO.md](docs/DEMO.md) |
| Kaynak kod | Bu depo |
| Tek sayfalık teknik açıklama ve bilinen sınırlamalar | [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md) |
| Seçilen track için ölçülebilir kanıt | [docs/KANIT.md](docs/KANIT.md) (ana track'ler C ve B, kanıt katmanı D) |
| İncelenebilir lead durumu, olaylar ve sipariş sonuçları | [docs/kanit-raporu.html](docs/kanit-raporu.html), canlı koşunun dökümü |
| Agent Testing Lab'de ölçümlü açık test çalışması | [docs/skor-kayitlari.md](docs/skor-kayitlari.md) |

## Kurulum ve çevrimdışı çalıştırma

Python 3.11 veya üstü gerekir. Aşağıdaki komutlar gerçek sandbox'a ve model API'sine hiçbir istek atmaz.

```powershell
cd agent
pip install -e ".[dev,llm]"
python -m pytest -q
python evals/scorecard.py 1000 7
python evals/reliability.py 200 8 1
python evals/replay.py lead_014 "Buyrun." "Fiyat ne kadar?"
```

## Gerçek sandbox'ta çalıştırma

`agent/.env.example` dosyası `agent/.env` adıyla kopyalanır; sandbox anahtarı, kilit ayarı ve Claude anahtarı
oraya yazılır. `.env` asla commit'lenmez.

```powershell
cd agent
python run.py doctor
python evals/live_run.py run lead_014 sc_08
```

`doctor` ayarları ve kilidin durumunu gösterir, ağa çıkmaz. İkinci komut bir müşteri için ajanı gerçek
sandbox'ta çalıştırır (yaklaşık 60 ile 95 istek, bir dakika kadar).

## Klasörler

| Yol | İçerik |
|---|---|
| [agent/](agent/README.md) | Ajanın kodu, sandbox'ın sahte kopyası, testler ve değerlendirme araçları |
| [docs/](docs/DURUM.md) | Tek sayfa, kanıt, demo akışı, skor kayıtları, güncel durum, takım kılavuzu |
| [plan/](plan/PLAN.md) | Ana plan ve ekleri: API akışları, konuşma tasarımı, test, demo |
| [site/](site/README.md) | Yarışma sitesinin ve API sözleşmesinin okunmuş notları |
| [playbook/](playbook/kitap-notlari.md) | Satış ve sistem kitaplarından çıkarılan kural seti |
| [Global Connect — Hackathon Case.pdf](<Global Connect — Hackathon Case.pdf>) | Organizatörün yarışma metni |

## Bilinen sınırlamalar

Dört canlı 10/10 koşusu küçük bir örnektir ve hepsi müşteriler tek tek çalıştırılarak alındı; otomatik mod ve
eşzamanlı çalışma gerçek sandbox'ta denenmedi. Gizli jüri senaryoları ölçülemedi. Konuşmanın gövdesini
şablonlar yazdığı için üslup kalıp gibidir. Tam liste [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md) içinde.
