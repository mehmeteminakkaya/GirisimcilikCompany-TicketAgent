# Kanıt: ölçümler ve nasıl yeniden üretilir

Bu belgedeki her rakam ölçümden gelir. Ölçülmeyen şeyler "ölçülmedi" diye yazılmıştır. Komutlar `agent/`
dizininde çalıştırılır. Son ölçüm: 28 Kasım 2026.

## Track C — Reliable Booking & Recovery

İstenen çıktı: aynı komut iki kez çalışınca çift sipariş oluşmaz.

| Bozulan şey | Sonuç | Test |
|---|---|---|
| Confirm yanıtı kaybolur | Aynı anahtarla tekrar; tek sipariş, tek bildirim | `tests/test_chaos.py` |
| Olaylar tekrar eder, sırası karışır, gecikir | Aynı sayıda mesaj, tek sipariş | `tests/test_chaos.py` |
| Süreç 8 farklı noktada ölür (teklif, yer ayırma, üç mesaj, confirm, aktivite, lead güncelleme) | Yeniden başlatınca tek sipariş, aynı sayıda mesaj | `tests/test_chaos.py` |
| Süreç ses görüşmesinin ortasında ölür | Aynı oturum sürer; hiçbir cümle iki kez söylenmez | `tests/test_chaos.py` |
| Teklif ile onay arasında fiyat değişir | Yeni fiyat söylenir, onay yeni fiyata alınır | `tests/test_chaos.py` |
| Yer ayırma süresi dolar | Yeniden ayrılır; tek sipariş | `tests/test_chaos.py` |
| Bilet dolu | Sipariş yok; "ayırdım" ya da "kaydedildi" denmez; takip görevi açılır | `tests/test_chaos.py` |
| 429 ve 503 dalgası | `Retry-After` süresine uyulur; iş tamamlanır | `tests/test_chaos.py` |
| Run sıfırlanır | Eski hafıza kullanılmaz | `tests/test_chaos.py` |

Gerçek sandbox'ta: sc_07 (aynı confirm iki kez) ve sc_06 (kontenjan değişimi) geçti.

```powershell
python -m pytest -q tests/test_chaos.py
```

## Track B — Stateful Omnichannel Orchestration

İstenen çıktı: ses, WhatsApp, e-posta geçişinde bütçe, rol ve hedef yeniden sorulmaz.

| Durum | Sonuç | Test |
|---|---|---|
| Ses görüşmesinden sonra WhatsApp özeti ve e-posta teklifi | Aynı bilet, aynı fiyat; bilinen bilgi yeniden sorulmaz (doğrulayıcı V11 bunu ayrıca engeller) | `tests/test_scenarios.py` |
| E-postadan satın alma | Tek yazışma; her yanıt müşterinin son mesajına bağlı; tek sipariş bildirimi | `test_email_purchase_stays_in_one_thread` |
| Türkçe–İngilizce karışık konuşma | Bağlam korunur, satış tamamlanır | `test_mixed_language_keeps_context` |
| Ses izni olmayan lead | Ses oturumu hiç başlatılmaz; WhatsApp ile başlanır | `test_no_voice_consent_starts_on_whatsapp` |
| Opt-out (kayıtta ya da konuşma sırasında) | Hiçbir temas denenmez; sonrasında hiçbir mesaj gitmez | `test_opted_out_lead_gets_no_contact_attempt` ve devamı |
| WhatsApp mesajı teslim edilemez | Aynı içerik bir kez e-postayla gider | `tests/test_chaos.py` |

Gerçek sandbox'ta: sc_04, sc_05, sc_08, sc_13 geçti.

## Track A — Intelligent Sales Decisioning

İstenen çıktı: bütçe veya segment değişince öneri tutarlı ve kurallara uygun değişir.

| Durum | Sonuç |
|---|---|
| CRM'de kurucu görünen müşteri kurucu olmadığını söyler | Community Pass, $169; kurucu kampanyası taşınmaz |
| Fiyat bütçeyi aşar | Açıkça söylenir; daha uygun bilet, eksikleriyle birlikte sunulur |
| ABD dışındaki kurucu ABD kampanyasını ister | Kural kampanya kaydından açıklanır; uygun kod uygulanır |
| İki kod birlikte istenir | Birleştirilemediği söylenir; en düşük fiyatı veren kod uygulanır |
| Almanya'daki yatırımcı | ABD kampanyası hiç anılmaz |

Gerçek sandbox'ta: sc_01 ve sc_02 geçti.

## Track D — Evaluation-Driven Agent Improvement

İstenen çıktı: birden çok personada tekrarlanabilir test ve başarısızlık analizi; en az bir iyileştirme
deneyi; önce ve sonra sonuçları.

### Değerlendirme setimiz

| Araç | Ne ölçer | Komut |
|---|---|---|
| Çevrimdışı testler (439) | Kurallar, senaryolar, kaos; her biri iki yanıt biçiminde | `python -m pytest -q` |
| Karne | 1.000 rastgele yapay müşteri: 22 lead, 19 soru ve itiraz türü, 2 dil, 3 kanal, hata enjeksiyonu | `python evals/scorecard.py 1000 <tohum>` |
| Tek vaka dökümü | Karnede kaçan bir müşterinin tüm konuşması | `python evals/scorecard.py one <tohum> <no>` |
| Model kontrolü | 16 zor cümlede Claude ile kuralların karşılaştırması | `python evals/llm_check.py` |
| Canlı koşu | Gerçek sandbox'ta tek lead, tam döküm | `python evals/live_run.py run <lead> <senaryo>` |

Karne her müşteri için şunlara bakar: yanlış fiyat söylendi mi, lead başına birden fazla sipariş var mı,
sunucu bir teması engelledi mi, doğrulayıcı bir metni reddetti mi, alması beklenen müşteri aldı mı.

### Deney 1 — Gerçek sandbox'ta hata sınıflandırması ve düzeltme

| | Önce | Sonra |
|---|---|---|
| Açık senaryo skoru | 6/10 | 10/10 |
| Fiyat doğruluğu | %0 | %100 |

Başarısızlıkların sınıfları ve düzeltmeleri:

| Hata sınıfı | Belirti | Kök neden | Düzeltme |
|---|---|---|---|
| Biçim | Fiyat doğruluğu %0 | Seste "231 dolar 20 sent" yazıyorduk; hakem 231 okuyor | Her kanalda `$231.20` |
| Protokol | İlk satış kaçtı | Onay olayının adı ve alanları varsayımımızdan farklıydı | `customer.approval_recorded`; onayı sunucu kaydettiyse yeniden sorulmuyor |
| Kanal | Ses sonrası yazılı takip eksik | Müşteri e-postayı seçince WhatsApp özeti gitmiyordu | Kısa özet her iki kanala |
| Protokol | CRM güncellemesi sürüm uyuşmazlığı veriyordu | Sürüm başlığı `"1-gzip"` biçiminde geliyordu | Sondaki ek atılıyor |
| Anlama | Müşterinin "lütfen e-postayla gönderin" sözü hedef olarak kaydedildi | Kanal isteği hedef sanılıyordu | Soru, itiraz, rol ve kanal isteği hedef sayılmıyor |

"Sonra" koşusu bir kez tekrarlandı: run sıfırlandıktan sonra, farklı lead adları ve persona davranışlarıyla
yine 10/10 (28 Kasım 2026, 20:19 UTC). Bu tekrar, organizatörün lead kaydını değiştirdiği (izinlerin run
durumuna taşındığı) sürüme karşı ve karşılama cümlesi açıkken yapıldı. İki koşu küçük bir örnektir.

Aynı koşuda bir hata sınıfı daha bulundu ve düzeltildi:

| Hata sınıfı | Belirti | Kök neden | Düzeltme |
|---|---|---|---|
| Sözleşme değişikliği | Ajan hiçbir lead'e ulaşmadı (28 istek, sıfır temas) | Lead kaydından izinler ve aşama kaldırılmış, run durumuna taşınmıştı | İstemci eksik alanları run durumundan tamamlıyor; okunamazsa temas yok. Sahte sandbox'a `lean` biçimi ve 12 test eklendi |

### Deney 2 — Müşteriyi anlama: kurallar ve Claude

16 bilerek zor cümle (dolaylı onay, koşullu evet, kapsamı belirsiz opt-out, talimat enjeksiyonu, rol beyanı).

| Anlayıcı | Doğru |
|---|---|
| Kural tabanlı | 8/16 |
| Claude (`claude-fable-5-2`, orta efor) | 16/16 |

Çağrı başına ortalama 2,3 saniye; yaklaşık 3.700 girdi ve 180 çıktı token. Riskli alanlarda kod temkinli
tarafı seçer: açık evet yalnızca onay sorusu beklenirken geçerlidir, opt-out için iki bulgudan daha
kısıtlayıcı olan kullanılır.

### Deney 3 — Karnenin bulduğu hatalar

Karne, elle yazılmış testlerin yakalamadığı şu hataları buldu; her biri düzeltildi ve kalıcı teste dönüştü:

| Bulgu | Düzeltme |
|---|---|
| Müşteri aynı şeyi yineleyince ajan aynı cümleyi tekrar ediyordu | Tekrar koruması: seste yazılı takibe bağlanır, yazılı kanalda mesaj yinelenmez |
| Müşteri aynı soruyu iki kez sorunca sesli görüşme erken kapanıyor, satış kaçıyordu | Yanıt aynı kalır, cümle değişir ("Az önce de belirttiğim gibi") |
| Ses metni 480 karakteri aşınca engelleniyordu | Tur kısaltılır: öneri cümlesi sonraki tura kalır |
| Bildirim mesajı yapay zekâ beyanı olmadan gidiyordu | Kanaldaki ilk mesaj her zaman kimlikle başlar |
| CRM güncellemesinde tek alan reddedilince tüm alanlar kayboluyordu | Kalan alanlar yazılır; reddedilen alan yeniden gönderilmez |
| Müşteri kart numarası ya da kendi telefonunu yazınca bilgi kayıtlara geçebiliyordu | Bilgi işlenmeden silinir; ajan kullanmadığını söyler |

Son durum, altı farklı tohumla:

| Tohum | Kural ihlali olmayan | Alması beklenende satış |
|---|---|---|
| 7 | 1000/1000 | 421/421 |
| 23 | 1000/1000 | 443/443 |
| 99 | 1000/1000 | 448/448 |
| 314 | 1000/1000 | 435/435 |
| 2027 | 1000/1000 | 450/450 |
| 55 | 1000/1000 | 426/426 |

Müşteri başına ortalama 45 istek. Karne sahte sandbox'a karşı çalışır; gerçek personaların davranışı
farklı olabilir.

### Deney 5 — Tekrar güvenilirliği (k'de k)

Tek bir başarılı konuşma kanıt değildir; jüri akışı da aynı senaryoyu farklı personalarla tekrarlar.
Müşteri hizmeti ajanları için önerilen ölçüyü kullandık (tau-bench, arXiv 2406.12045): bir görevin
k denemesinin **hepsi** geçiyor mu?

Her görev bir müşteri niyetidir (hangi lead, hangi itirazlar, alacak mı, vazgeçecek mi). Aynı görev 8 kez,
her seferinde başka bir dil, satın alma kanalı, hata enjeksiyonu ve yanıt biçimiyle koşturulur.

| Tohum | Konuşma | Deneme başarısı | 8'de 8 geçen görev |
|---|---|---|---|
| 1 | 200 görev x 8 = 1.600 | 1600/1600 | 200/200 |
| 2 | 200 görev x 8 = 1.600 | 1600/1600 | 200/200 |

Koşullar: hata yok, kayıp confirm yanıtı, yinelenen olay, karışık olay sırası, hız sınırı, teslim hatası,
dolu bilet; üç yanıt biçimi (iki eski biçim ve 28 Kasım akşamı gelen yalın lead kaydı). 14 görev türü:
düz alıcı, itirazlı alıcı, kararsız, ilgisiz, opt-out, kayıtlı opt-out, insan isteyen, meşgul, tarih
çakışması, talimat enjeksiyonu, çekingen onay, çift onay, rol değişimi, birden çok bilet.

İlk koşuda sonuç 1556/1600 ve 185/200 idi. Kalan 44 denemenin hepsi tek bir örüntüydü: ses izni olmayan
müşteri e-postadan almak istiyordu. İncelemede hatanın ajanda değil yapay müşteride olduğu görüldü:
müşteri e-posta istediğini hiç söylemiyordu. Yapay müşteri düzeltildi; ajan kodu değişmedi. Bu
kombinasyon eski karnede hiç yoktu, yani rapor bir kapsam boşluğunu ortaya çıkardı.

```powershell
python evals/reliability.py 200 8 1
```

Ölçüm sahte sandbox'a ve kendi yazdığımız müşterilere karşıdır.

### Kanıt raporu

`python evals/report.py`, ajanın yerel kayıtlarından [kanit-raporu.html](kanit-raporu.html) sayfasını üretir:
her tur için müşterinin sözü, ajanın bunu nasıl anladığı, seçilen hamle, söylenen metin ve metnin dayandığı
kayıtlar (teklif, bilet, SSS, oturum). Depodaki sayfa 28 Kasım 2026, 20:15 UTC canlı koşusundandır:
3 lead, 3 sipariş, 23 ajan turunun 19'u bir kayda dayalı (kalan 4'ü selamlama ve kapanış), modelin yazdığı
6 karşılama cümlesi kabul edildi, engellenen metin yok, 49 yan etkinin her biri tek kez gerçekleşti.

### Deney 4 — Modelin yazdığı cümlenin güvenliği

Model yanıtın başına tek bir karşılama cümlesi önerir. Bu cümle bilgi taşıyamaz.

| Girdi | Sonuç |
|---|---|
| 9 Türkçe ve 9 İngilizce zararlı cümle (garanti, uydurma fiyat, sahte kod, "siparişiniz onaylandı", "seyahat dahil", aciliyet, "insanım", kart isteme) | Hiçbiri gönderilmedi; satış yine tek siparişle bitti (`test_unsafe_model_text_is_dropped_before_it_is_sent`) |
| Uygun karşılama cümleleri, 4 itiraz kümesi × 3 kanal × 2 dil | Kullanıldı; fiyat, bilet ve sipariş sayısı değişmedi (`test_model_written_lead_in_never_changes_the_facts`) |
| Gerçek Claude, 16 cümle | 11 cümle önerdi; denetim 7'sini kabul etti, 4'ünü temkinli davranıp attı (içinde "onay", "ödeme", "certainly", "hemen" geçtiği için) |

Atılan dört cümle zararsızdı; denetim bilerek fazla sıkıdır, çünkü atılan cümlenin maliyeti yalnızca biraz
daha kalıp bir yanıttır.

## Ölçeklenebilirlik

| Ölçüm | Sonuç |
|---|---|
| 21 lead, istek başına rastgele gecikmeyle, sırayla | 22,7 sn |
| Aynı iş, 4 lead eşzamanlı | 7,8 sn |
| Aynı iş, 25 lead eşzamanlı | 2,1 sn |
| Üç durumda da | 21 sipariş, lead başına en çok 1, izinsiz temas 0 |

Ölçüm sahte sandbox'a karşıdır (`test_autopilot_over_all_leads`). Gerçek sandbox'ta eşzamanlı çalışma
**ölçülmedi**; orada gördüğümüz tek veri, yaklaşık 700 ardışık istekte hiç 429 alınmadığıdır. Olaylar
`event_id` ile tekilleştirilir, 429 ve `TEAM_BUSY` yanıtlarında `Retry-After` süresine uyulur.

## Ölçülmeyenler

- Gerçek sandbox'ta aynı senaryonun farklı personalarla tekrarı.
- Gerçek sandbox'ta eşzamanlı lead işleme ve hız sınırının penceresi.
- Gizli senaryolardaki sonuç (yalnızca jüri çalıştırır).
- Karşılama cümlesinin gerçek sandbox'taki skora etkisi.
- Konuşma başına toplam model maliyeti (çağrı başına token ölçüldü; konuşma başına çağrı sayısı tura bağlı).
