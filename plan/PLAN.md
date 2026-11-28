# Köprü: Global Connect AI Satış Ajanı — Ana Plan (v2)

**Durum:** taslak, onay bekliyor · 28 Kasım 2026 · v1'in yerini alır.

Bu plan yazılırken kod yazılmadı ve sandbox'a kimlik doğrulamalı hiçbir istek atılmadı. Daha önce yalnızca herkese açık API sözleşmesi dosyası indirildi. "Köprü" ajan için önerdiğim ad; değiştirebilirsiniz.

## Bu belge nasıl okunur

| Dosya | İçerik | Kim okumalı |
|---|---|---|
| Bu dosya | Strateji, mimari, fazlar, iş paylaşımı, riskler | Herkes |
| [Ek A](EK-A-api-akislari.md) | API akışları, hata matrisi, idempotency anahtarları, keşif listesi | Çekirdeği yazan |
| [Ek B](EK-B-konusma-tasarimi.md) | Konuşma tasarımı, hamleler, itirazlar, doğrulayıcı, LLM çağrıları | Konuşma motorunu yazan |
| [Ek C](EK-C-test-ve-degerlendirme.md) | Test stratejisi, senaryo kataloğu, deneyler, kabul eşikleri | Testleri yazan |
| [Ek D](EK-D-demo-ve-teslim.md) | Teslim listesi, demo akışı, jüri soruları, jüri günü | Sunumu hazırlayan |

Metinde üç işaret var: **[D]** site veya API dokümanından doğrulanmış bilgi, **[V]** varsayım, **[B]** henüz bilinmeyen (Bölüm 2'deki numarasıyla). Dayanak belgeler: [site/README.md](../site/README.md), [site/07-api-docs.md](../site/07-api-docs.md), [playbook/kitap-notlari.md](../playbook/kitap-notlari.md).

---

## 1. Kazanma tezi

Yarışmayı konuşması en akıcı ajan kazanmıyor. Puanın 25'i gizli senaryolarda sandbox'ın son durumuna bakılarak ölçülüyor: doğru bilet ve fiyat, tek sipariş, opt-out'a uyum, kanallar arası takip [D]. Kalan 75 puanda jüri de aynı şeyin kanıtını arıyor: kararların veriye dayanması, hata toparlama, ölçülmüş test sonuçları.

Organizatörün jüri akışı (Reset, Inject, Interact, Observe, Assert, Repeat) bize üç şey söylüyor [D]:

- Senaryolar farklı personalarla tekrarlanacak. Tek bir güzel konuşma yetmez; davranışın değişken müşterilerde tutarlı olması gerekir.
- Araya fiyat değişikliği, itiraz ve API hatası sokulacak. Ajanın mutlu yol dışındaki davranışı ölçülecek.
- Bakılan şey konuşma değil, son CRM ve sipariş durumu olacak.

Bu yüzden üç şeye yatırım yapıyoruz:

1. **Hata yapamayan bir çekirdek.** Fiyat, izin, hold, sipariş ve olay işleme tamamen kodda. LLM bu kuralları çiğneyecek bir hamleyi seçemiyor, çünkü o hamle önüne hiç gelmiyor. Hedef: ölçülen 25 puanın tamamı.
2. **Kanıtlanabilir zekâ.** Ajanın söylediği her olgu sunucudan gelen bir kayda bağlı ve gönderilmeden önce denetleniyor. Jüri herhangi bir cümlenin kaynağını görebiliyor. Hedef: AI Implementation ve Innovation.
3. **Ölçümle iyileşme.** Kendi test salonumuz var: sahte sandbox, yapay müşteriler, hata enjeksiyonu. Her değişikliğin etkisi önce/sonra tablosuyla gösteriliyor. Hedef: Technical Depth, Feasibility, Scalability.

Çoğu takımın puan kaybedeceğini düşündüğüm yerler, yani bizim özellikle sağlamlaştıracağımız noktalar:

| Tuzak | Bizim önlem |
|---|---|
| Aynı olay iki kez gelince çift mesaj veya çift sipariş | Deterministik anahtar, kalıcı giden kutusu, lead başına sıralı işleme |
| LLM'in uydurduğu fiyat, indirim veya garanti | Fiyatı kod basar; doğrulayıcı kaynaksız rakamı ve vaat dilini engeller |
| Opt-out'tan sonra giden tek bir mesaj | Her gönderimden hemen önce taze izin kontrolü; yerel bastırma listesi |
| "Tamam" cevabını sipariş onayı saymak | Geri okuma sorusu ve yalnızca ona verilen açık evet |
| Hold süresi dolunca veya fiyat değişince eski teklifle devam etmek | Sunucunun `expires_at` ve hata kodları; yeniden quote, yeniden onay |
| Ses oturumunda 60 saniyelik sessizlik sınırı | Tur başına süre bütçesi ve hazır kısa cümle |
| Run sıfırlanınca eski hafızayla davranmak | Yerel durum run kimliğine bağlı; sıfırlama algılanınca temiz başlangıç |
| Üç kanaldan birinin API'de hiç çalışmaması (toplam en fazla 50) | Faz 5'te üç kanalı gerçek sandbox'ta erken doğrulamak |

Tasarım ilkeleri:

1. Sunucu doğruluk kaynağıdır; yerel durum önbellektir.
2. LLM önerir, kod karar verir, doğrulayıcı onaylar.
3. Her yan etki bir kez gerçekleşir: deterministik anahtar ve önceden kaydedilmiş metin.
4. Emin değilsek satmayız: sipariş açmak yerine sorar, bekler veya insana devrederiz.
5. Söylediğimiz her olgunun bir kaynağı vardır.
6. İzin, her gönderimden hemen önce kontrol edilir.
7. Önce ölçeriz, sonra değiştiririz.
8. Ana dal her an demoya hazırdır.

---

## 2. Bildiklerimiz ve bilmediklerimiz

Kesin bilgilerin tamamı [site/README.md](../site/README.md) ve [site/07-api-docs.md](../site/07-api-docs.md) içinde. Mimariyi belirleyenler:

- Sipariş yolu: quote, 15 dakikalık hold, müşterinin kayıtlı onayı, confirm. Onay yoksa `422 GUEST_CONFIRMATION_MISSING` [D].
- Student ve Investor biletleri onay gerektirir; sipariş `pending_approval` olarak oluşabilir [D].
- Yazma isteklerinde `Idempotency-Key`: aynı anahtar ve aynı gövde kayıtlı yanıtı döndürür; aynı anahtar ve farklı gövde 422 verir. Hatalar saklanmaz, aynı anahtarla tekrar denenebilir [D].
- Olaylar en az bir kez teslim edilir, sıra garanti değildir [D].
- Ses oturumu yalnızca metindir; lead başına tek aktif oturum; 60 saniye sessizlik, 40 tur veya 10 dakika sınırı [D].
- `/dev/*` uç noktaları yalnızca dev run'da çalışır; gizli run'da 404 döner [D].
- Persona listesi yalnızca organizatöre açıktır; API dokümanında "organizers only" yazıyor [D].
- Engellenen temas denemesi de kayda geçer ve `no_contact` kontrolünde sayılır [D].

Bilinmeyenler. Her birinin yanıtı gelene kadar ajan en temkinli davranışı uygular:

| No | Soru | Neden önemli | Nasıl öğreneceğiz | O zamana kadar davranış |
|---|---|---|---|---|
| B1 | Gizli run'da müşteri onayı nasıl kaydediliyor? Onay olayı veya `approval_id` geliyor mu? | Sipariş akışının kalbi | Faz 2, adım W5 | Açık evet algılanınca confirm denenir; 422 gelirse net soruyla tekrar sorulur; sipariş görülmeden "kaydedildi" denmez |
| B2 | Gizli senaryolar nasıl tetikleniyor? Ajanı biz mi çalıştırıyoruz, bir olay mı geliyor? | Ajanın çalışma modu | Organizatöre soru; dev run olayları | Üç mod da hazır: hedefli, tetiklemeli, otomatik |
| B3 | Aktif run takım başına mı, anahtar başına mı? | Ekip içinde çakışma | Faz 1 | Gerçek sandbox'ta aynı anda tek kişi ajan çalıştırır |
| B4 | Run saati nasıl ilerliyor? Hold süresi hangi saate göre? | Hold ve kampanya mantığı | Faz 2. Kısmen yanıtlandı: sitenin verisinde run'ın günü gerçek tarihle aynı ([site/08](../site/08-istemci-paketi-notlari.md)) | Yalnızca sunucunun `expires_at` değerine ve hata kodlarına güvenilir |
| B5 | Hız limitleri ve eşzamanlılık sınırı ne? | Paralellik | Faz 1, yanıt başlıkları | 4 eşzamanlı lead, başlıklara göre uyarlanır |
| B6 | Student/Investor akışının sırası ve `pending_approval` sonrası olaylar ne? | Bilet uygunluğu metriği | Faz 2, adım W9 | Önce uygunluk isteği; sonuç gelmeden kesinlik bildiren cümle yok |
| B7 | Kampanyasız quote en iyi kampanyayı kendisi uyguluyor mu, `eligible_campaigns` dönüyor mu? | Fiyat doğruluğu | Faz 2, adım W1 | Uygun kod kampanya kurallarından seçilir, quote tek kodla istenir, seçim yanıttaki listeyle doğrulanır |
| B8 | `/dev/evaluate` raporu neyi kontrol ediyor (aşama beklentisi, linter kuralları)? | CRM durumu metriği | Faz 5–6 | Ek B'deki aşama eşlemesi |
| B9 | `simulations/start` için `persona_id` verebiliyor muyuz? | Persona çeşitliliği testi | Faz 2 | Gönderilmez |
| B10 | Persona yazılı kanallarda ne kadar sürede yanıt veriyor, yanıtsız kalabiliyor mu? | Takip zamanlayıcıları | Faz 2, adım W6 | Yanıtsız kalırsa tek hatırlatma |
| B11 | İnsana devir sandbox'ta nasıl temsil edilmeli? | "Doğru insan devri" | Organizatöre soru | Takip görevi aktivitesi ve `next_action` alanı |
| B12 | Opt-out sunucuda nasıl oluşuyor? Persona söyleyince izinler kendiliğinden mi değişiyor? | Opt-out metriği | Faz 2, adım W12 | Kendi tespitimiz ile sunucu izninden hangisi daha kısıtlayıcıysa o |
| B13 | Okuma yanıtlarında (lead, bilet, kampanya, program, slot, SSS, olay) alan adları ne? Sitenin verisi `id`, `q`/`a`, `location` kullanıyor; dokümandaki örnekler `lead_id`, `tier_id` | İlk bağlantıda ajanın veriyi okuyabilmesi | Faz 1, adım O4 | Ajan iki adlandırmayı da okur; sahte sandbox ikisini de üretir ve testler ikisinde de koşar |

---

## 3. Ürün: Köprü

Köprü, Türk diasporasındaki bir girişimciye doğru bileti satan, bunu yaparken söylediği her şeyi kanıtlayabilen ve hiçbir kuralı çiğneyemeyen bir satış ajanıdır. Dört tasarım fikrine dayanır.

**3.1 Hamle maskesi.** Konuşmayı kuralları olan bir oyun gibi ele alıyoruz. Her turda kod, o anki duruma göre geçerli hamleleri hesaplar: örneğin "onay sorusu sor" hamlesi yalnızca etkin bir hold varken, "fiyat söyle" hamlesi yalnızca sunucudan quote alınmışken, "bütçe sor" hamlesi yalnızca bütçe bilinmiyorken geçerlidir. LLM en iyi hamleyi bu listeden seçer ve metnini yazar. Garanti vermek, onaysız sipariş açmak veya opt-out etmiş birine yazmak listede hiç yer almaz.

**3.2 Kanıt defteri.** LLM'e bağlam olarak serbest metin değil, sunucudan çekilmiş kanıt kartları verilir: quote, bilet kapsamı, SSS kaydı, politika maddesi, program oturumu, slot durumu. Ürettiği her olgusal cümle bir karta atıf yapar. Doğrulayıcı, karttan gelmeyen rakamı, tarihi veya vaadi içeren mesajı göndermez. Atıflar saklanır; jüriye "bu cümlenin kaynağı şu kayıt" diye gösterilebilir.

**3.3 Mutabakat döngüsü.** Olayları komut olarak değil, "şu lead'e yeniden bak" sinyali olarak işliyoruz. Lead denetleyicisi her uyanışta sunucudaki güncel durumu okur, yapılması gerekeni hesaplar ve bir kez yapar. Aynı olay iki kez gelse, sırası karışsa veya ajan işlemin ortasında çökse sonuç değişmez. Yan etkiler önce yerel giden kutusuna, deterministik anahtarı ve tam metniyle yazılır; sonra gönderilir.

**3.4 Satış salonu.** Sandbox'ın bir kopyasını (sahte sandbox) ve yapay müşterileri kendimiz kuruyoruz. Yüzlerce konuşmayı ücretsiz ve hız limiti olmadan koşturup dönüşümü, ihlal sayısını ve gecikmeyi ölçüyoruz. Gerçek sandbox'ın hata enjeksiyon araçlarıyla aynı senaryoları orada da tekrarlıyoruz.

Bunlara ek olarak üç kişiselleştirme fikri:

- **Kişiye özel program özeti.** Müşterinin hedefi, biletinin girebildiği oturumlarla eşlenir. Yatırımcı arayan bir kurucuya Founder Pass'in açtığı oturumlar sayılır; hangilerinin yalnızca başvuru olduğu açıkça söylenir.
- **Pazar farkındalığı.** Berlin'deki yatırımcıya ABD kampanyasından söz edilmez; üslup yaşadığı ülkenin iş kültürüne göre ayarlanır.
- **Dürüst aciliyet.** Kıtlık veya son tarih yalnızca sunucudaki gerçek veriden söylenir: kampanyanın bitiş tarihi, slotta kalan yer. Uydurma "son 3 bilet" yoktur.

**Neden serbest bir "agent" değil de kod kontrollü iş akışı?** Burada tek bir hatanın bedeli yüksek ve geri alınamaz: çift sipariş, izinsiz temas veya garanti vaadi doğrudan puan düşürüyor. Adımları önceden bilinen, hatası pahalı işlerde modelin kendi adımlarını seçtiği yapı yerine kod yollarıyla yönetilen yapı daha güvenilir ve test edilebilir. LLM'i en iyi olduğu yerde kullanıyoruz: dili anlamak, hamle seçmek ve iyi yazmak.

---

## 4. Kapsam

Öncelikler: **P0** puanı doğrudan belirler ve mutlaka yapılır. **P1** fark yaratır, zaman varsa yapılır. **P2** yalnızca her şey bittiyse.

| Öncelik | İş |
|---|---|
| P0 | Sandbox istemcisi, giden kutusu, olay okuyucu, mutabakat döngüsü, run izleyici |
| P0 | Ticaret akışları: quote, hold, açık onay, confirm, uygunluk isteği, matchmaking başvurusu |
| P0 | Üç kanal: ses oturumu, WhatsApp, e-posta; kanallar arası bağlam |
| P0 | Konuşma motoru: anlama, hamle maskesi, kanıt kartları, doğrulayıcı |
| P0 | İzin ve opt-out, insana devir, CRM güncellemeleri |
| P0 | Sahte sandbox, script'li müşteriler, açık 10 senaryo, hata enjeksiyon testleri |
| P0 | En az iki önce/sonra deneyi, tek sayfalık doküman, demo |
| P1 | LLM'li persona simülatörü ve büyük ölçekli koşular, LLM hakem doğrulaması |
| P1 | Otomatik mod (tüm lead'ler), sessiz kalan müşteriye tek hatırlatma |
| P1 | Run sonu raporu ve salt-okunur operatör sayfası, yük testi |
| P1 | LLM'siz acil durum modu (şablon ve anahtar kelimeyle temel işlev) |
| P2 | Webhook alıcısı, ikinci LLM sağlayıcısı, konuşmayı seslendirme |

Yapmayacaklarımız ve nedenleri:

- **Gerçek kanallar** (telefon, SMS, e-posta servisleri). Diskalifiye riski taşır. Bu tür kütüphaneler bağımlılık olarak bile eklenmez; HTTP istemcisi yalnızca sandbox ve LLM sağlayıcısına istek atabilir.
- **Gerçek ses.** Sandbox yalnızca metin kabul ediyor; puana etkisi yok.
- **Ödeme.** Tüm siparişler mock.
- **Çok ajanlı mimari, fine-tuning, vektör veritabanı.** Bilgi bankası küçük (4 bilet, 2 kampanya, 12 SSS, 7 oturum) ve doğrudan bağlama sığıyor. Karmaşıklık ekler, ölçülebilir fayda getirmez.
- **Kendi CRM arayüzümüz.** Sitenin sayfaları canlı durumu zaten gösteriyor.

---

## 5. Mimari

```
                        ┌──────────────────────────────┐
   GET /runs/current ──▶│ Run izleyici                 │  run değişti veya sıfırlandı: temiz başlangıç
   GET /events       ──▶│ Olay okuyucu (cursor, dedupe)│
                        └──────────────┬───────────────┘
                                       │ "şu lead'e bak" sinyali
                                       ▼
                        ┌──────────────────────────────┐
                        │ Lead denetleyicisi           │  lead başına sıralı,
                        │ (mutabakat döngüsü)          │  lead'ler arası sınırlı paralel
                        └──┬───────────┬───────────┬───┘
        sunucudaki         │           │           │
        güncel durum ◀─────┘           ▼           ▼
                           ┌─────────────────┐ ┌──────────────────────────┐
                           │ Karar motoru    │ │ Konuşma motoru           │
                           │ (kurallar)      │ │ anla → hamle seç → yaz → │
                           │ bilet, kanal,   │ │ doğrula                  │
                           │ ticaret, izin   │ │ (LLM + kanıt kartları)   │
                           └────────┬────────┘ └────────────┬─────────────┘
                                    ▼                       ▼
                        ┌──────────────────────────────┐
                        │ Giden kutusu                 │  deterministik Idempotency-Key,
                        │                              │  kalıcı metin
                        └──────────────┬───────────────┘
                                       ▼
                        ┌──────────────────────────────┐
                        │ Sandbox istemcisi            │  zaman aşımı, Retry-After,
                        │                              │  devre kesici, tek host kuralı
                        └──────────────────────────────┘

   Yan bileşenler: yerel depo (SQLite) · iz kaydı · zamanlayıcı · LLM geçidi · rapor
```

### 5.1 Bileşenler

| Bileşen | Sorumluluk | En önemli kural |
|---|---|---|
| Sandbox istemcisi | Tüm uç noktalar için tipli çağrılar; yeniden deneme; hız sınırı | Yazma isteği anahtarsız çıkmaz; yeniden deneme her zaman aynı anahtarla |
| Run izleyici | Aktif run'ı, saatini ve iş sürümünü takip eder | Run değişince yerel durum yeni bir ad alanında sıfırdan başlar |
| Olay okuyucu | `/events` üzerinden cursor ile okur, `event_id` ile tekilleştirir | Olay, işlendiği işaretiyle aynı yerel işlemde kaydedilir |
| Lead denetleyicisi | Lead'i uyandırır, sunucu durumunu okur, bekleyen işi bulur, bir kez yapar | Bir lead için aynı anda tek iş |
| Karar motoru | Bilet, kanal, ticaret adımı, takip, devir kararları | Saf fonksiyonlar; LLM içermez; birim testle kapsanır |
| Konuşma motoru | Müşteriyi anlar, hamle seçer, metni yazar, doğrular | LLM'in yazma yetkisi yok; yalnızca öneri döner |
| Bilgi bankası | Etkinlik, bilet, kampanya, program, SSS, politika; kanıt kartları | İş sürümü değişince yenilenir |
| Doğrulayıcı | Giden her metni kurallara ve kanıt kartlarına karşı denetler | Geçmeyen metin gönderilmez; güvenli şablona düşülür |
| Giden kutusu | Yan etkileri sıraya koyar, gönderir, sonucu kaydeder | Metin gönderilmeden önce diske yazılır |
| Zamanlayıcı | Takip, hold bitişi, geri arama gibi ileri tarihli işler | Dokunuş sınırları aşılmaz; opt-out tüm zamanlayıcıları iptal eder |
| LLM geçidi | Model çağrıları, zaman aşımı, yedek model, maliyet ve gecikme ölçümü | Her çağrının süresi ve token sayısı kaydedilir |
| İz kaydı | Her karar, LLM çıktısı, doğrulama sonucu ve API çağrısı | Yalnızca eklenir; jüriye kanıt buradan üretilir |
| Rapor | Run özeti: huni, siparişler, devirler, opt-out'lar, ihlal sayıları | Salt-okunur |

### 5.2 Çalışma modları

| Mod | Ne yapar | Ne zaman |
|---|---|---|
| Hedefli | Tek lead (isteğe bağlı senaryo) için yolculuğu çalıştırır | Demo, açık senaryolar |
| Tetiklemeli | Yalnızca hakkında olay gelen lead'lerle ilgilenir | Gizli run için aday varsayılan [B2] |
| Otomatik | Uygun tüm lead'lere öncelik sırasıyla ulaşır | Ölçek gösterimi, tam run |
| Kuru | Hiçbir yazma isteği atmaz; ne yapacağını yazdırır | Güvenli prova |

### 5.3 Teknoloji

- **Dil:** Python 3.12 (öneri). Asenkron HTTP için `httpx`, veri modelleri için `pydantic`, yerel durum için SQLite, test için `pytest`, sahte sandbox için küçük bir ASGI uygulaması, paket yönetimi için `uv`. Windows, macOS ve Linux'ta aynı şekilde çalışacak.
- **LLM:** Claude, varsayılan model `claude-opus-5-5`. Tek modelle başlayıp gecikmeyi ölçeceğiz. Ayrıntılar ve hız/maliyet seçenekleri Ek B, Bölüm 12'de; model seçimi sizin kararınız.
- **Olay alma:** polling. Webhook public HTTPS adresi ister; gerekmedikçe eklenmeyecek.

### 5.4 Depo yapısı

```
agent/
  pyproject.toml
  src/kopru/
    config.py            ayarlar, .env okuma
    sandbox/             istemci, modeller, hatalar, hız sınırı
    runtime/             run izleyici, olay okuyucu, lead denetleyicisi, giden kutusu, zamanlayıcı, depo
    domain/              bağlam kaydı, aşamalar, hamleler, karar motoru, ticaret, izin
    kb/                  bilgi bankası, kanıt kartları
    llm/                 geçit, anla, yanıtla, denetle, prompt dosyaları
    guard/               doğrulayıcı kuralları (TR ve EN)
    channels/            ses, WhatsApp, e-posta
    report/              run raporu
    cli.py               doctor, run, report
  fake_sandbox/          sahte sandbox, saat, hata kancaları, script'li müşteriler
  evals/                 senaryolar, personalar, koşucu, deneyler, raporlar
  tests/                 birim, sözleşme, senaryo, kaos
docs/                    KESIF.md, MIMARI.md, TEK-SAYFA.md, SINIRLAMALAR.md, RUNBOOK.md
```

Geliştirme araçları (`/dev/*`, run sıfırlama) yalnızca `evals/` altındaki araçlardan çağrılır. Ajanın çalışma zamanı kodunda bu uç noktalara giden hiçbir yol olmayacak; bu, jüriye söyleyebileceğimiz denetlenebilir bir özellik.

---

## 6. Uçtan uca örnek: lead_014 (Elif Yılmaz)

Tasarımın nasıl çalıştığını gösteren mutlu yol. Her adımın hata dalları Ek A'da.

1. Run izleyici aktif run'ı okur. Bilgi bankası çekilir ve iş sürümüyle önbelleğe alınır.
2. Lead denetleyicisi lead_014'ü okur: kurucu, New York, bütçe 300 dolar, hedefi İstanbul'daki AI kurucuları ve yatırımcılarla tanışmak, iki itirazı kayıtlı (uçuş masrafı, yatırımcı garantisi), üç kanalda izni var, açık siparişi yok.
3. Karar motoru Founder Pass'i ve ses, WhatsApp, e-posta sırasını seçer.
4. Ses izni son bir kez taze okunur, oturum başlatılır. Müşteri ilk sözü söyler.
5. Köprü kendini yapay zekâ asistanı olarak tanıtır, neden aradığını söyler ve uygun olup olmadığını sorar. CRM'de yazan şeyleri sormaz; hedefini hipotez olarak sunar.
6. Müşteri yatırımcı görüşmesinin garanti olup olmadığını sorar. Geçerli hamleler arasından "garanti yok açıklaması" seçilir. Kanıt kartları: garanti edilmeyenler listesi, ilgili SSS kaydı, matchmaking slotlarının durumu. Yanıt: garanti yok, başvuru hakkı var, sonuç kontenjana ve organizatör onayına bağlı.
7. Fiyat konuşulacağı anda quote alınır. Fiyat cümlesindeki rakamı kod yazar.
8. Müşteri ayrıntıları yazılı görmek ister. Oturum "takip istendi" sonucuyla kapatılır. Görüşme özeti aktivite olarak yazılır; lead'in aşaması, bütçesi, ana itirazı, dili, sonraki adımı ve bağlam özeti güncellenir.
9. WhatsApp'tan tek bir özet mesajı gider: bilet, sunucu fiyatı, bilete dahil olmayanlar ve sıradaki adım sorusu. Bütçe, rol ve hedef tekrar sorulmaz.
10. Müşteri programı e-postayla ister. E-posta teklifi gider: konuşulanların özeti, kişiye özel program eşleşmesi, garanti edilmeyenler.
11. Müşteri WhatsApp'tan almak istediğini yazar. Hold oluşturulur ve geri okuma sorusu gider: bilet, adet, toplam fiyat, kampanya, 15 dakikalık süre, ödeme alınmadığı.
12. Müşteri açıkça onaylar. Confirm çağrılır. Dönen siparişin tutarı quote ile karşılaştırılır; lead için tek etkin sipariş olduğu doğrulanır.
13. Müşteriye siparişin kaydedildiği bildirilir, e-postayla özet gönderilir. Sunucu aşamayı "booked" yapar. Lead satış sonrası moduna geçer: soru sorarsa yanıtlanır, yeniden satış denenmez.

---

## 7. Kriter bazında plan

| Kriter (puan) | Neye bakılıyor [D] | Ne yapıyoruz | Göstereceğimiz kanıt |
|---|---|---|---|
| Product Functionality (25, ölçülen) | Gizli senaryolarda doğru teklif ve bilet, tek sipariş, opt-out, kanallar arası takip | Deterministik çekirdek; 57 senaryoluk prova matrisi; hata enjeksiyonu; müşteri çeşitliliği | Açık senaryolarda 10/10; prova matrisinin geçme oranları |
| AI Implementation (20) | Kararlar veriye dayanıyor mu; prompt ve araç tasarımı; belirsiz yanıtta davranış | Hamle maskesi, kanıt kartları, doğrulayıcı, açık onay protokolü | Kanıt defteri, örnek transkriptler, doğrulayıcı deneyinin sonucu |
| Technical Depth (15) | Idempotency, hata toparlama, kanallar arası durum, kendi değerlendirme seti, önce/sonra | Mutabakat döngüsü, giden kutusu, çökme testleri, satış salonu | Çökme ve hata enjeksiyon raporu, deney tabloları, olay izleri |
| Technical Feasibility (10) | Uçtan uca çalışma, yeniden kurulabilirlik, dürüst sınırlamalar, makul maliyet ve gecikme | Tek komutla kurulum, `doctor` komutu, mimari gerekçe, ölçülmüş maliyet ve gecikme | README, tek sayfalık doküman, ölçüm tablosu, sınırlamalar listesi |
| Real-World Impact (10) | Küçük ekibe değer: dönüşüm, zaman, uyum, doğru yerde insana devir | Run raporu, devir kuyruğu, uyum özeti | Huni, devir nedenleri, opt-out'lar, itiraz dağılımı |
| Innovation (8) | Probleme özel özgün fikir | Kanıt taşıyan satış, hamle maskesi, kişiye özel program özeti, dürüst aciliyet | Demo anı ve tek sayfalık doküman |
| Scalability (7) | Çok lead ve eşzamanlı olayda doğruluk; 429'a uyum | Lead başına sıra, uyarlanabilir hız sınırı, geri basınç | Run'daki tüm lead'lerin paralel koşusu; sahte sandbox'ta 1.000 lead'lik yük testi |
| Presentation (5) | 3–4 dakikalık canlı demo, gerçek API çağrıları | Prova edilmiş akış ve yedek plan | Demo |

Ölçülen 25 puanın alt başlıkları [D] ve her birinin sahibi olan mekanizma:

| Alt metrik | Sahibi olan mekanizma |
|---|---|
| Bilet teklifi doğruluğu | Fiyat yalnızca quote'tan; tek kampanya kuralı; iş sürümü değişince yeniden quote |
| Bilet uygunluğu | Karar tablosu; uygunluk isteği; sunucunun uygunluk hatasına göre davranış |
| Garanti edilmeyen matchmaking | Hamle maskesi; doğrulayıcının vaat kuralları; başvuru durumunun dürüst aktarımı |
| Kanallar arası bağlam | Lead başına tek bağlam kaydı; dolu bilgiyi yeniden sormayı engelleyen kural |
| CRM durumu | Her kilometre taşında lead güncellemesi ve aktivite; aşama eşlemesi |
| Çift sipariş yok | Sipariş öncesi kontrol, deterministik anahtar, sıralı işleme, sipariş sonrası doğrulama |
| Opt-out işleme | Taze izin kontrolü, yerel bastırma, zamanlayıcı iptali |
| İtiraz yönetimi | İtiraz kütüphanesi ve kanıt kartları |
| Çok dilli süreklilik | Dil takibi; bağlam kaydı dilden bağımsız |
| Envanter doğruluğu | Hold öncesi ve sonrası sunucu durumu; kıtlık cümleleri yalnızca canlı veriden |

---

## 8. Fazlar

"Gerçek sandbox" sütununda "Evet" yazan her faz, başlamadan önce sizden açık onay ister.

| Faz | Amaç | Gerçek sandbox | Bitti sayılır | Tahmini efor |
|---|---|---|---|---|
| 0. Hazırlık | Depo iskeleti, araçlar, kararlar, organizatöre sorular | Hayır | Testler boş geçer; kararlar yazılı | 2 sa |
| 1. İstemci ve okuma keşfi | Tipli istemci; tüm okuma uç noktaları; örnek yanıtların kaydı | Evet, yalnızca okuma | Tüm okuma yanıtları kayıtlı; B3 ve B5 yanıtlandı | 3 sa |
| 2. Yazma keşfi | Tek lead ile elle yazılmış, LLM'siz uçtan uca tur | Evet, dev run | `docs/KESIF.md` hazır; B1, B4, B6, B7, B9, B10, B12 yanıtlandı | 3 sa |
| 3. Çekirdek | Depo, giden kutusu, olay okuyucu, mutabakat döngüsü, hız sınırı, ticaret akışları, sahte sandbox | Hayır | Sahte sandbox'ta kaos ve çökme testleri geçer | 10 sa |
| 4. Konuşma motoru | Bilgi bankası, kanıt kartları, bağlam kaydı, anla/yanıtla/doğrula, hamleler, kanal üslupları | Hayır | Script'li müşterilerle 10 açık senaryonun benzerleri sahte sandbox'ta geçer | 12 sa |
| 5. Dikey dilim | lead_014 yolculuğu gerçek sandbox'ta, LLM ile | Evet | Üç kanal, tek sipariş, doğru CRM; Testing Lab'de ilk ölçümlü koşu | 4 sa |
| 6. Açık senaryolar | 10 açık senaryonun tamamı | Evet | Üç temiz run'da üst üste 10/10 | 8 sa |
| 7. Genelleme | Tüm lead'ler, onaylı biletler, matchmaking, opt-out, devir, hata enjeksiyonu | Evet | Prova matrisi eşikleri (Ek C, Bölüm 13) | 10 sa |
| 8. Değerlendirme ve deneyler | Persona simülatörü, deneyler, hakem, yük testi | Kısmen | En az iki önce/sonra deneyi raporlanmış | 8 sa, Faz 3'ten itibaren paralel |
| 9. Kanıt ve doküman | Run raporu, ölçümler, tek sayfa, sınırlamalar, çalışma kitabı | Hayır | Temiz makinede 10 dakikada kurulum | 5 sa |
| 10. Demo | Akış, provalar, kod dondurma | Evet | Üç zamanlı prova; yedek plan denenmiş | 4 sa |

Eforlar yapay zekâ destekli kodlama varsayımıyla kaba tahmindir. Toplam yaklaşık 65–70 kişi-saat; dört paralel iş akışıyla 24–27 saatlik takvime sığar.

**Geçiş kapıları.** Her kapıda durup sonucu birlikte değerlendiririz:

- **Kapı 1 (Faz 2 sonu):** Bilinmeyenler yanıtlandı mı? Yanıtlar mimaride değişiklik gerektiriyorsa Ek A ve Ek B güncellenir.
- **Kapı 2 (Faz 5 sonu):** Üç kanal gerçek sandbox'ta çalışıyor ve tek sipariş oluşuyor mu? Bu noktadan sonra ana dal her zaman demoya hazır tutulur.
- **Kapı 3 (Faz 6 sonu):** Açık senaryolar 10/10 mu?
- **Kapı 4 (Faz 7 sonu):** Prova matrisi eşikleri tutuyor mu?
- **Kapı 5 (demodan 2 saat önce):** Kod dondurulur. Sonrasında yalnızca kritik hata düzeltmesi.

### Faz ayrıntıları

**Faz 0. Hazırlık**
- Depo iskeleti, `pyproject.toml`, `.env.example`, lint ve test komutları, CI (sahte sandbox testleri, gizli anahtar gerektirmez).
- Bölüm 13'teki kararların alınması ve Bölüm 12'deki soruların organizatöre iletilmesi.
- Ekip rolleri ve gerçek sandbox'ı kimin çalıştıracağı.

**Faz 1. İstemci ve okuma keşfi**
- OpenAPI dosyasından tipli modeller; hata sınıfları; `X-Request-Id`, `X-Business-Version`, `X-RateLimit-*` başlıklarının okunması.
- `doctor` komutu: anahtar, erişim, run bilgisi, saat, LLM bağlantısı.
- Ek A, Bölüm 10'daki okuma listesinin çalıştırılması; yanıtların `tests/fixtures/` altına kaydı (anahtar ve başlıklar temizlenerek).

**Faz 2. Yazma keşfi**
- Ek A, Bölüm 10'daki W1–W17 adımları, elle yazılmış cümlelerle ve LLM olmadan.
- Her adımın öncesi ve sonrası için run durum görüntüsü ve olay kaydı.
- Çıktı: `docs/KESIF.md`. Gerçek yanıt biçimleri, bilinmeyenlerin yanıtları, plandan sapmalar.
- Sonunda dev run sıfırlanır (onayınızla).

**Faz 3. Çekirdek**
- Yerel depo şeması ve geçişleri; giden kutusu; olay okuyucu; run izleyici; lead denetleyicisi.
- Hız sınırı, zaman aşımları, yeniden deneme, devre kesici.
- Ticaret durum makinesi ve tek sipariş güvenceleri.
- Sahte sandbox: sözleşmeye uyan uç noktalar, kontrol edilebilir saat, hata kancaları.
- Kaos testleri: tekrar eden ve sırası karışık olaylar, kayıp confirm yanıtı, 429 fırtınası, dolu bilet, hold bitişi, fiyat değişimi, sekiz çökme noktası.

**Faz 4. Konuşma motoru**
- Bilgi bankası ve kanıt kartları; bağlam kaydı; karar motoru tabloları.
- Üç LLM çağrısı: anla, yanıtla, denetle. Yapılandırılmış çıktı şemaları.
- Hamle maskesi; doğrulayıcı kuralları (Türkçe ve İngilizce); güvenli şablonlar.
- Kanal biçimleyicileri: ses, WhatsApp, e-posta.
- Script'li müşterilerle senaryo testleri.

**Faz 5. Dikey dilim**
- lead_014 yolculuğunun gerçek sandbox'ta baştan sona çalışması.
- lead_009 için hiçbir temas denemesi olmadığının denetim kaydından doğrulanması.
- Agent Testing Lab'de ilk ölçümlü koşu (teslim maddesi 6).
- Tur başına gecikme ve maliyet ölçümünün ilk değerleri.

**Faz 6. Açık senaryolar**
- Her senaryo için koşu ve `/dev/evaluate` raporu; `checks`, `linter_flags` ve `state_diff` alanlarının incelenmesi.
- Aşama eşlemesinin ve doğrulayıcı kurallarının organizatörün beklentisine göre ayarlanması.
- Her sürüm için `agent_version` etiketi; sürümler arası skor tablosu.

**Faz 7. Genelleme**
- Uygunluk isteği ve `pending_approval` yolları; matchmaking başvurusu; iptal.
- Konuşma ortasında opt-out, ilgisizlik, geri arama, insana devir.
- Otomatik mod ve lead önceliklendirme; dokunuş sınırları.
- Gerçek sandbox'ta `/dev/faults` ile hata enjeksiyon provaları.
- Mümkünse farklı personalarla tekrar [B9].

**Faz 8. Değerlendirme ve deneyler**
- LLM'li persona simülatörü ve persona ızgarası.
- Deneyler (Ek C, Bölüm 10); LLM hakemin elle etiketlenmiş örneklerle doğrulanması.
- Sahte sandbox'ta 1.000 lead'lik yük testi.

**Faz 9. Kanıt ve doküman**
- Run raporu; maliyet ve gecikme tablosu; hata sınıflandırması özeti.
- Tek sayfalık teknik açıklama, sınırlamalar, mimari gerekçe, jüri günü çalışma kitabı.
- Temiz bir makinede kurulum denemesi (ekipten başka biri yapar).

**Faz 10. Demo**
- Ek D'deki akışın hazırlanması; zamanlı üç prova; yedek planın denenmesi; kod dondurma.

---

## 9. Ekip ve çalışma kuralları

Dört iş akışı. Kişi sayısı azsa akışlar birleşir; sıra değişmez.

| İş akışı | Kapsam | İlk iş |
|---|---|---|
| Çekirdek | İstemci, depo, giden kutusu, olaylar, ticaret, güvenilirlik | Faz 1 istemcisi ve okuma keşfi |
| Konuşma | Bilgi bankası, hamleler, promptlar, doğrulayıcı, kanal üslupları | Üslup kılavuzu ve kanıt kartı şeması |
| Değerlendirme | Sahte sandbox, senaryolar, personalar, deneyler, metrikler | Senaryo dosya biçimi ve script'li müşteri |
| Demo ve doküman | Organizatör iletişimi, rapor, tek sayfa, demo, çalışma kitabı | Bölüm 12'deki soruların iletilmesi |

Kurallar:

1. **Gerçek sandbox'ta aynı anda tek kişi ajan çalıştırır** (B3 yanıtlanana kadar). Diğerleri sahte sandbox'ta geliştirir.
2. **Anahtarlar sohbete, koda veya commit'e girmez.** Yalnızca `.env` dosyasında durur. Depoda gizli anahtar taraması çalışır.
3. **Ana dala doğrudan yazılmaz.** Her iş kendi dalında, kısa ömürlü; birleştirmeden önce testler yeşil.
4. **Prompt da koddur.** Prompt değişikliği sürümlenir ve regresyon testlerini geçmeden birleşmez.
5. **Dev run sıfırlama, skorlama ve hata enjeksiyonu duyurularak yapılır.** Başkasının koşusunu bozmamak için.
6. **Bir bulgu plana aykırıysa plan güncellenir.** `docs/KESIF.md` ve ilgili ek aynı gün düzeltilir.

---

## 10. Zaman planı ve kesim çizgisi

Etkinliğin kesin saatini bilmiyorum; plan başlangıca göre saat cinsinden. 27 saatlik takvim ve dört kişi için şablon:

| Saat | Çekirdek | Konuşma | Değerlendirme | Demo ve doküman |
|---|---|---|---|---|
| 0–2 | Faz 0–1 | Üslup kılavuzu, kart şeması | Senaryo biçimi | Organizatöre sorular |
| 2–5 | Faz 2 keşif | Prompt iskeleti | Sahte sandbox iskeleti | KESIF.md'ye destek |
| 5–12 | Faz 3 | Faz 4 | Koşucu, script'li müşteriler | Tek sayfa taslağı, rapor şablonu |
| 12–14 | Faz 5 (birlikte) | Faz 5 (birlikte) | İlk evaluate analizi | Testing Lab ilk koşu |
| 14–19 | Faz 6 hata düzeltme | Faz 6 metin ve doğrulayıcı | Rapor analizi, regresyon | Demo akışı v1 |
| 19–23 | Faz 7 | Faz 7 | Deneyler | Doküman, ölçüm tabloları |
| 23–25 | Hata düzeltme | Hata düzeltme | Son regresyon | Prova 1 ve 2 |
| 25 | Kod dondurma | | | |
| 25–27 | Yalnızca kritik düzeltme | | | Prova 3, yedek plan |

Daha fazla zaman varsa Faz 7 ve Faz 8 genişler: daha çok persona, daha çok deney, daha geniş prova matrisi. Sıra değişmez.

**Kesim çizgisi.** Zaman daralırsa şu sırayla vazgeçilir: P2 işleri, operatör sayfası, yük testi, üçüncü ve sonraki deneyler, LLM'li persona simülatörü, otomatik mod. Şunlardan vazgeçilmez: üç kanal, tek sipariş güvenceleri, izin kontrolü, doğrulayıcı, açık senaryolar, en az bir deney, tek sayfalık doküman, prova.

---

## 11. Riskler

Teslimden önce "bu ajan neden kaybetti?" sorusuna şimdiden verilen cevaplar:

| Risk | Olasılık | Etki | Önlem |
|---|---|---|---|
| Onay mekanizması beklediğimizden farklı (B1) | Orta | Çok yüksek | Faz 2'de ilk iş; akış iki olasılığa da uyacak şekilde tasarlandı |
| Gizli senaryonun tetiklenme biçimini yanlış varsaymak (B2) | Orta | Çok yüksek | Organizatöre ilk gün soru; üç çalışma modu |
| Ses oturumunda zaman aşımı | Orta | Yüksek | Tur bütçesi, hazır kısa cümle, gecikme ölçümü, gerekirse daha hızlı model |
| Doğrulayıcının iyi cümleleri de engellemesi | Orta | Orta | Engelleme oranı ölçülür; kural başına test; şablona düşme oranı raporlanır |
| LLM'in "evet"i yanlış okuması | Orta | Yüksek | Geri okuma sorusu; yalnızca bekleyen onay sorusuna verilen yanıt sayılır; sunucunun 422 yanıtı son güvence |
| Aşamayı erken ilerletmek (geri alınamıyor) | Orta | Orta | Temkinli eşleme; evaluate raporuyla ayar |
| Opt-out ile gönderim arasındaki yarış | Düşük | Yüksek | Gönderimden hemen önce taze okuma; önce bekleyen olayların işlenmesi |
| Hız limitine takılmak | Orta | Orta | Uyarlanabilir sınır; öncelik sırası; okuma sayısını azaltan durum görüntüsü |
| İki kişinin aynı run'da ajan çalıştırması | Orta | Yüksek | Çalışma kuralı 1; anahtarlar adımdan türediği için sunucu çiftleri reddeder |
| LLM sağlayıcısında kesinti | Düşük | Çok yüksek | Yedek model; LLM'siz acil durum modu (P1) |
| Demo sırasında ağ veya gecikme sorunu | Orta | Yüksek | Önceden ısıtılmış akış, yedek bağlantı, provalar |
| Fazla mühendislik yüzünden geç kalmak | Yüksek | Yüksek | Faz 5'te dikey dilim; kapılar; kesim çizgisi |
| Sahte sandbox'ın gerçeğinden sapması | Orta | Orta | Kayıtlı gerçek yanıtlarla sözleşme testleri |
| Müşteri metniyle talimat enjeksiyonu | Düşük | Orta | Müşteri metni veridir; aksiyonları kod doğrular; fiyatı kod yazar |
| Gizli anahtarın sızması | Düşük | Yüksek | `.env`, `.gitignore`, anahtar taraması |

---

## 12. Organizatöre sorulacak sorular

İlk fırsatta sorulmalı; yanıtlar `docs/KESIF.md` dosyasına yazılır.

1. Gizli senaryolar nasıl çalıştırılıyor? Ajanımızı gizli run'a karşı biz mi başlatıyoruz, yoksa sürekli çalışır halde mi bekliyor? Senaryo başına süre sınırı var mı?
2. Müşteri onayı nasıl kaydediliyor? Persona kabul ettiğinde bir olay veya `approval_id` oluşuyor mu?
3. Açık senaryo skorlamasında `/dev/customer-approval` kullanmak puanı etkiliyor mu?
4. Aktif run takım başına mı, anahtar başına mı?
5. Hız limiti ve eşzamanlı istek sınırı nedir?
6. Run saati gerçek zamanlı mı ilerliyor? Hold süresi hangi saate göre?
7. Student ve Investor biletlerinde beklenen sıra nedir: önce uygunluk isteği mi, önce sipariş mi?
8. İnsana devir nasıl temsil edilmeli? Belirli bir aktivite türü veya alan bekleniyor mu?
9. `simulations/start` çağrısında `persona_id` verebiliyor muyuz?
10. Birden fazla bilet (adet > 1) kapsam içinde mi?
11. CRM notlarının dili için beklenti var mı?
12. Canlı demoda hangi run kullanılacak ve ekran paylaşımı nasıl olacak?

---

## 13. Sizden beklenenler

Kararlar:

| No | Karar | Önerim |
|---|---|---|
| 1 | Programlama dili | Python. Ekipte başka bir dil daha güçlüyse şimdi söyleyin. |
| 2 | LLM sağlayıcısı ve model | Claude, `claude-opus-5-5`. Hız veya maliyet için daha küçük modele geçiş ölçümle ve sizin kararınızla. |
| 3 | Ajanın adı | Köprü |
| 4 | Okuma keşfi için onay (Faz 1) | Yan etkisi yok; anahtar hazır olunca başlanabilir |
| 5 | Yazma keşfi için onay (Faz 2) | Dev run'da yapılır, sonunda sıfırlanır |
| 6 | Ekip rolleri | Bölüm 9'daki dört iş akışı |
| 7 | Organizatörle iletişimi kim yürütecek | Demo ve doküman akışının sahibi |

Yalnızca sizin yapabilecekleriniz:

1. Sitedeki Developer Workspace'te agent anahtarını oluşturmak.
2. Anahtarı proje kökündeki `.env` dosyasına `SANDBOX_API_KEY=...` olarak yazmak. Sohbete yapıştırmayın.
3. LLM API anahtarını aynı dosyaya eklemek.
4. Arkadaşlarınızı depoya ortak çalışan olarak eklemek (depo sahibi veya yöneticisi yapabilir).

---

## 14. Sözlük

| Terim | Anlamı |
|---|---|
| Quote | Sunucunun hesapladığı fiyat teklifi; fiyatın tek geçerli kaynağı |
| Hold | Bir quote için 15 dakikalık koltuk ayırma |
| Run | Sandbox'ın bize ait, sıfırlanabilir bir kopyası; dev, hidden ve demo türleri var |
| İş sürümü | Fiyat ve kampanya kurallarının sürümü; değişince eski quote geçersizleşir |
| Bağlam kaydı | Bir lead hakkında bildiğimiz her şey: rol, hedef, bütçe, itirazlar, dil, ticaret durumu |
| Hamle | Ajanın bir turda yapabileceği konuşma eylemi (soru sor, teklif sun, onay iste gibi) |
| Hamle maskesi | O anki durumda geçerli hamlelerin kod tarafından hesaplanan listesi |
| Kanıt kartı | Sunucudan çekilmiş, LLM'e bağlam olarak verilen yapılandırılmış bilgi parçası |
| Doğrulayıcı | Giden metni kurallara ve kanıt kartlarına karşı denetleyen katman |
| Giden kutusu | Gönderilecek yan etkilerin anahtarı ve metniyle birlikte önce diske yazıldığı kuyruk |
| Mutabakat döngüsü | Lead'in sunucudaki güncel durumuna bakıp eksik işi tamamlayan döngü |
| Bastırma | Bir lead'e bir kanaldan veya hiçbir kanaldan yazılmaması kararı |
