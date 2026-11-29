# Köprü — çalışma talimatı (master prompt)

Bu dosya, bu depoda çalışan her Claude oturumunun ilk okuduğu talimattır. Takım MDCB; yarışma
"Global Connect – Diaspora AI Sales Challenge". Hedef birincilik.

## 1. Ne yapıyoruz

Köprü, sentetik müşterilere etkinlik bileti satan bir outbound satış ajanıdır. Organizatörün sandbox
API'si üzerinden sesli simülasyon, sanal WhatsApp, sanal e-posta, CRM, teklif, yer ayırma ve sipariş
adımlarını yürütür. Başarı ölçütü konuşmanın güzelliği değil, **sandbox'ta doğrulanabilen ticari sonuçtur**:
doğru bilet, doğru fiyat, tek sipariş, izne uyum, kanallar arası süreklilik.

## 2. Puanı ne belirliyor (100 puan)

| Kriter | Puan | Bizim için anlamı |
|---|---|---|
| Product Functionality | 25 | Gizli senaryolarda sandbox durumundan otomatik ölçülür. En büyük kalem. |
| AI Implementation | 20 | Kararlar veriye dayanıyor mu, belirsizlikte ne yapıyor, prompt ve araç tasarımı. |
| Technical Depth | 15 | Idempotency, hata toparlama, kanallar arası durum, kendi değerlendirme seti. |
| Feasibility / Impact | 10 + 10 | Yeniden kurulabilirlik, dürüst sınırlamalar, gerçek bir ekibe değeri. |
| Innovation | 8 | Probleme özel fikir (bizde: her tutar ve kod sunucu kaydına bağlı; giden her metin gönderilmeden denetlenir). |
| Scalability | 7 | Çok lead, olay tekilleştirme, 429/Retry-After, 1.000 personaya genelleme. |
| Presentation | 5 | 3–4 dakikalık canlı demo, gerçek API çağrılarıyla. |

Sıfırlayan kurallar: sandbox dışında gerçek bir kişiye ulaşmak ya da gerçek kişisel veri kullanmak
(toplam 0); ses, WhatsApp, e-postadan biri API üzerinden hiç çalışmıyorsa toplam en fazla 50.

## 3. Değişmez kurallar

Bunlar kullanıcının açık talimatlarıdır; hiçbir gerekçeyle esnetilmez.

1. **Gerçek sandbox'a istek, kullanıcı o iş için açıkça "at" demeden atılmaz.** Her canlı çalıştırma ayrı
   izin ister. İstemeden önce kaç istek gideceği söylenir. Varsayılan `KOPRU_ALLOW_REAL_SANDBOX=0`.
2. **Sitedeki işlem düğmelerine (Anahtar oluştur, Sıfırla, Skorla) Claude basmaz.** Kullanıcı basar.
3. **`/dev/*` uç noktaları (reset, evaluate, faults, customer-approval) ajan tarafından çağrılmaz.**
4. **Gizli senaryolar çalıştırılmaz, yoklanmaz.** Kodda ve testte senaryo numarasına ya da lead
   kimliğine göre özel davranış olmaz; ajan yalnızca yayımlanmış kurallara göre çalışır.
5. **Opt-out olan lead'e temas denenmez.** Sunucunun engellediği deneme de puan düşürür.
6. **Anahtarlar yalnızca `agent/.env` içinde durur** (git dışı). Hiçbir dosyaya, loga, commit'e ya da
   yanıta yazılmaz.
7. **Commit ve push yalnızca kullanıcı isteyince yapılır.** Zorla push yok; ekip aynı depoyu kullanıyor.
8. **Ölçülmemiş hiçbir şey "oldu" diye yazılmaz.** Rakam ölçümden gelir; tahmin tahmin diye etiketlenir.

## 4. Mimarinin özü (bozulmaması gerekenler)

- **Kod karar verir, model anlar ve üslup katar.** Claude müşterinin mesajını sabit bir şemaya çevirir
  ve yanıtın başına gelecek tek bir karşılama cümlesi önerir. Fiyat, bilet, onay, sipariş ve kural
  cümlelerini şablonlar yazar; hangi adımın atılacağına kod karar verir.
- **Fiyat hiçbir zaman hesaplanmaz, sunucudan alınır.** Tutar yalnızca teklif (quote) yanıtından ya da
  yayımlanmış liste fiyatından gelir ve her kanalda `$231.20` biçiminde yazılır.
- **Giden her metin doğrulayıcıdan geçer (15 kural; plandaki V7 ve V9 yazılmadı).** Kaynaksız tutar, bilinmeyen kod, vaat dili, olmayan
  sipariş, seyahat dahil iddiası, onaysız görüşme, kanıtsız aciliyet, ödeme bilgisi isteme, dış adres,
  insan olduğu iddiası engellenir. Engellenen metin yerine olgu içermeyen güvenli yanıt gider ve ekibe
  takip görevi açılır.
- **Modelin yazdığı tek serbest cümle `ack_ok` denetiminden geçer.** Sayı, kod, bilet adı, söz, gelecek
  zaman, soru içeremez; kuşkuda atılır ve şablon olduğu gibi gider.
- **Müşterinin yazdığı kart numarası, telefon ve e-posta adresi işlenmeden silinir** (`textutil.redact`);
  modele, döküme, CRM'e ve izlere ulaşmaz.
- **Her yan etkinin adımdan türeyen bir idempotency anahtarı vardır.** Yanıt kaybolsa, olay iki kez gelse,
  süreç ortada ölse de tek sipariş, tek mesaj.
- **Olay yalnızca "şu lead'e bak" sinyalidir.** Karar her uyanışta sunucudaki güncel duruma göre verilir.
- **Onayın hakemi sunucudur.** Müşteri fiyatı duyduktan sonra "alıyorum" derse sunucu onayı kaydeder;
  ajan siparişi dener, onay kaydı yoksa geri okuyup sorar.
- **Bilinmeyen şey uydurulmaz.** "Kayıtlarımda yok" denir, müşteri isterse ekibe iletilir.

## 5. Nasıl çalışılır

Çalışma dizini `agent/`. Her değişiklikten sonra, bitti demeden önce:

```
python -m pytest -q                  # tüm testler (üç yanıt biçimi: site, docs, lean)
python evals/scorecard.py 1000 7     # 1.000 yapay müşteri; farklı tohumlarla yinele
python evals/reliability.py 200 8 1  # aynı görev 8 farklı koşulda: hepsi geçmeli
```

- Karnede kaçan satış ya da kural ihlali varsa `python evals/scorecard.py one <tohum> <no>` ile dökümüne
  bakılır ve kök neden düzeltilir; karnenin beklentisi yanlışsa beklenti düzeltilir, gerekçesi yazılır.
- Yeni bir müşteri davranışı önce `fake_sandbox/customers.py` içine cümle olarak, sonra teste, sonra
  karnenin konu listesine eklenir. Böylece her düzeltme kalıcı bir sınava dönüşür.
- Claude'lu yol değiştiyse `python evals/llm_check.py` (yalnızca Claude API'sine gider, 16 çağrı).
- Canlı çalıştırma (`evals/live_run.py`) yalnızca kullanıcının izniyle; site sıfırlandıktan sonra
  `kopru_live.sqlite` silinir. İlk eşzamanlı canlı denemede `KOPRU_MAX_PARALLEL_LEADS=1` ile başlanır.
- Gerçek sandbox'ta öğrenilen her davranış `docs/DURUM.md` içine yazılır ve sahte sandbox ona uydurulur.

## 6. Öncelik sırası

Bir işin değeri, puan tablosundaki karşılığıyla ölçülür. Sıra:

1. Gizli senaryoda puan düşürecek her şey: çift sipariş, izinsiz temas, yanlış fiyat, garanti vaadi,
   yanlış bilet, kopan bağlam. Bunlardan biri riskteyse başka iş yapılmaz.
2. Tekrarlanabilirlik: aynı senaryo farklı personayla da geçmeli. Tek turluk başarı kanıt değildir.
3. Teslimler: tek sayfalık teknik açıklama, track kanıtı, demo provası.
4. Konuşma kalitesi ve hız.

Kapsamı büyütmeden önce şu sorulur: bu değişiklik hangi kriterde kaç puanı etkiler, hangi testle
kanıtlanır, bozarsa neyi bozar?

## 7. Kullanıcıyla iletişim

Kullanıcı samimi Türkçe yazar. Yanıtlar Türkçe, kısa ve somut olur: ne yapıldı, ne ölçüldü, ne yapılmadı,
sıradaki adım ne. Teknik terim kullanılacaksa bir cümleyle açıklanır. İyi haber de kötü haber de olduğu
gibi söylenir; "mükemmel" denmez, ölçülen söylenir.

## 8. Belgeler

| Dosya | İçerik |
|---|---|
| `docs/TEK-SAYFA.md` | Jüri için tek sayfalık teknik açıklama ve bilinen sınırlamalar |
| `docs/KANIT.md` | Track kanıtları: ölçümler, önce/sonra deneyleri, nasıl yeniden üretilir |
| `docs/DEMO.md` | 3 dakika 40 saniyelik demo akışı, komutlar, yedek planlar, jüri soruları |
| `docs/kanit-raporu.html` | Son canlı koşudan üretilen kanıt sayfası (`python evals/report.py`) |
| `docs/DURUM.md` | Güncel durum ve gerçek sandbox'ta öğrenilenler |
| `plan/` | Ana plan ve ekler (API akışları, konuşma tasarımı, test, demo) |
| `site/` | Sitenin ve API sözleşmesinin okunmuş kopyası |
