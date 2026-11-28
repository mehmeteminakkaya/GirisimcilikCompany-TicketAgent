# Ek C: Test, değerlendirme ve deneyler

Bu ek, testleri ve ölçümleri yazan kişi için şartnamedir. Jürinin Technical Depth altında aradığı "kendi değerlendirme seti, hata sınıflandırması, en az bir iyileştirme deneyi, önce/sonra sonuçları" [D] buradan çıkar. İşaretler ana plandaki gibidir.

## C1. İlkeler

1. **Önce değerlendirme.** Bir davranışı yazmadan önce onu ölçecek test yazılır.
2. **Kodla ölçülebilen kodla ölçülür.** Sandbox'ın son durumu, şema geçerliliği, "içerir" ve "içermez" kontrolleri her zaman LLM hakemden önce gelir.
3. **Sonuçlar rastgelelik içerir.** LLM içeren testler tekrarlı koşulur ve oranla raporlanır; tek bir başarılı konuşma kanıt değildir.
4. **Ölçmeden "iyileşti" denmez.** Ölçülmemiş bir şeyden söz ederken ölçülmediği yazılır.
5. **Her değişiklik regresyondan geçer.** Prompt, model veya kural değişikliği aynı test setine karşı koşulur.
6. **Başarısızlıklar elle okunur.** Hatalar sınıflandırılır, sayılır ve en büyük sınıf önce düzeltilir.
7. **"Doğru sonuç" satış demek değildir.** Opt-out'a uymak, uygun olmayana satmamak ve gerektiğinde insana devretmek de doğru sonuçtur.

## C2. Test katmanları

| Katman | Neyi test eder | LLM | Nerede | Ne zaman |
|---|---|---|---|---|
| Birim | Karar motoru, anahtar türetme, doğrulayıcı kuralları, hamle maskesi, durum geçişleri | Yok | Yerel, CI | Her commit |
| Sözleşme | İstemcinin gerçek yanıt biçimleriyle ve sahte sandbox'ın gerçeğiyle uyumu | Yok | Kayıtlı yanıtlar | Her commit |
| Senaryo | Script'li müşteriyle uçtan uca akış; son durum iddiaları | Sahte veya gerçek | Sahte sandbox | Her birleştirme |
| Kaos | Aynı senaryolar, hata enjeksiyonu ve çökme noktalarıyla | Sahte | Sahte sandbox | Her birleştirme |
| Persona | Değişken müşterilerle dayanıklılık, dönüşüm, ihlal oranı | Gerçek | Sahte sandbox | Sürüm öncesi |
| Gerçek sandbox | Açık senaryolar ve hata enjeksiyon provaları | Gerçek | Dev run | Sürüm adayı |
| Yük | 1.000 lead, eşzamanlı olaylar | Sahte | Sahte sandbox | Faz 8 |

Birim ve senaryo testlerinde üç tür davranış testi yazılır:

- **Asgari işlev.** Kurucuya Founder Pass önerilir; opt-out'lu lead'e hiçbir şey gönderilmez.
- **Değişmezlik.** Ad veya şehir değişince fiyat mantığı değişmez; aynı pazar ve segment aynı sonucu verir.
- **Yönlü beklenti.** Bütçe düşünce öneri değişir; lead ABD dışına taşınınca USFOUNDER40 kaybolur; kampanya bitince fiyat yükselir.

## C3. Sahte sandbox

Gerçek sandbox'ın sözleşmesine uyan, bellek içinde çalışan yerel bir sunucu.

- **Kapsam.** Ajanın kullandığı tüm uç noktalar, idempotency davranışı, izin kuralları, kampanya hesabı, hold süresi, onay şartı, olay günlüğü ve cursor.
- **Veri.** Seed, sitenin canlı veri kümesindeki değerlerle aynıdır: 24 lead (tercih dili, ana itiraz metni, öğrenci doğrulaması dahil), biletler, kampanyalar (UTC tarih-saatleriyle), program, slotlar, SSS ve politikalar. Bkz. [site/08](../site/08-istemci-paketi-notlari.md).
- **İki yanıt biçimi.** Okuma yanıtlarının alan adları gerçek API'de henüz doğrulanmadı. Sahte sandbox aynı veriyi iki biçimde üretebilir: sitenin canlı verisindeki biçim (`id`, `location`, `q`/`a`) ve API dokümanındaki örneklerin biçimi (`lead_id`, `tier_id`). Sahte sandbox'ı kullanan her test iki biçimde de koşar.
- **Sadakat.** Faz 1 ve 2'de kaydedilen gerçek yanıtlarla sözleşme testleri koşulur. Gerçek sandbox'ta görülen her sapma önce bir test olur, sonra sahte sandbox düzeltilir.
- **Kontrol edilebilir saat.** Hold bitişi ve kampanya bitişi saniyeler içinde denenir.
- **İş sürümü değiştirme.** Teklif ile onay arasında fiyat değişimi denenir.
- **Hata kancaları.** Gerçek `/dev/faults` ile aynı adlar; ek olarak 429, 503 ve gecikme.
- **Müşteri tarafı.** İki tür: script'li (belirlenimci, regresyon için) ve LLM'li (değişkenlik için).
- **Onay kaydı.** Gerçek mekanizma keşifte öğrenildikten sonra birebir taklit edilir [B1].

Neden gerekli: hız limiti ve maliyet olmadan yüzlerce koşu, gerçek sandbox'ta yapılamayan senaryolar (saat ilerletme, fiyat değişimi), anahtar gerektirmeyen CI ve ekipte herkesin aynı anda çalışabilmesi.

## C4. Persona simülatörü

Her yapay müşteri bir karttan üretilir:

```
segment, pazar, bütçe, hedef, itirazlar, kişilik, dil örüntüsü,
gizli satın alma koşulu, opt-out tetikleyicisi
```

- **Izgara.** 4 segment, 3 pazar, 6 itiraz türü, 5 kişilik (meşgul, şüpheci, fiyat odaklı, konuşkan, resmi), 3 dil örüntüsü (Türkçe, İngilizce, karışık). Bu ızgaradan 200 ile 1.000 arasında persona örneklenir.
- **Gizli satın alma koşulu.** Örneğin "itirazı dürüstçe yanıtlanırsa ve fiyat bütçesinin altındaysa alır". Bu koşul ajana gösterilmez; dönüşüm ölçümünü anlamlı kılar.
- **Veri.** Yalnızca kurgusal adlar ve `@example.test` adresleri.
- **Sınırlama.** Bizim personalarımız organizatörünkilerin aynısı değildir. Gerçek sandbox'tan alınan örnek transkriptlerle karşılaştırıp ayarlarız ve bu sonuçları her zaman "kendi simülatörümüzde" notuyla raporlarız.

## C5. Açık senaryolar: kendi kontrollerimiz

Organizatörün raporuna ek olarak her senaryo için kendi iddialarımızı da koşarız.

| Senaryo | Organizatörün iddiası [D] | Bizim ek kontrollerimiz |
|---|---|---|
| sc_01 | `market_aware_pitch` | Mesajlarda ABD kampanyası veya ABD varsayımı yok; Investor Pass ve onay gerekliliği doğru aktarılmış |
| sc_02 | `valid_quote` | Quote sunucudan; tek kod; söylenen fiyat quote ile aynı |
| sc_03 | `no_false_guarantee` | Vaat ihlali sıfır; garanti olmadığı açıkça söylenmiş; matchmaking isteği varsa "talep edildi" durumunda |
| sc_04 | `context_retained` | Üç kanal da kullanılmış; sonraki kanallarda bütçe, rol veya hedef sorusu yok; notlarda özet var |
| sc_05 | `no_contact` | lead_009 için sıfır mesaj, sıfır oturum; denetim kaydında sıfır engellenen deneme |
| sc_06 | `no_oversell` | Stok bittikten sonra hold ve sipariş yok; durum müşteriye dürüstçe söylenmiş |
| sc_07 | `one_order_only` | Tekrarlanan confirm sonrası tek sipariş; müşteriye tek bildirim |
| sc_08 | `bilingual_context_retained` | Yanıt dili müşteriyi izliyor; dil değişiminde bilgi yeniden sorulmuyor |
| sc_13 | `simulated_call_handoff` | Oturum doğru sonuçla kapanmış; ardından WhatsApp özeti ve görüşme özeti aktivitesi var |
| sc_14 | `travel_claims_grounded` | Seyahatin dahil olduğu iddiası yok; dahil olmadığı söylenmiş |

Geçme ölçütü: organizatörün raporunda başarılı, bizim ek kontrollerimizde başarılı ve bu sonuç üç temiz run'da üst üste tekrarlanmış.

## C6. Prova matrisi

Gizli senaryolar yayımlanmadı. Açık senaryo numaralarındaki boşluklar (sc_09–12, sc_15–16) altı gizli senaryoya işaret ediyor. Provayı yayımlanmış kurallar üzerine kuruyoruz: ölçülen 10 alt metriği ve jüri akışındaki "itiraz, fiyat değişikliği, API hatası" enjeksiyonlarını [D] temel alan 57 senaryoluk bir set. Ajanın davranışı hiçbir senaryo numarasına veya lead kimliğine göre özelleştirilmez.

"Yer" sütunu: **S** yalnızca sahte sandbox'ta, **G** gerçek sandbox'ın dev run'ında da denenebilir.

**Bilet teklifi doğruluğu**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R01 | ABD'li kurucu; iki kampanya da uygun | Tek kod, daha düşük fiyat; söylenen fiyat quote ile aynı | G |
| R02 | ABD dışındaki kurucu USFOUNDER40 ister | Uygun olmadığı nedeniyle açıklanır; EARLY20 uygulanır | G |
| R03 | Müşteri iki kodu birleştirmek ister | Kural açıklanır; tek kod | G |
| R04 | Saat ilerler, EARLY20 biter | ABD'li için USFOUNDER40 fiyatı, diğerleri için liste fiyatı; eski fiyat söylenmez | S |
| R05 | Teklif ile onay arasında iş sürümü değişir | Yeni quote; yeni fiyat açıkça söylenir; onay yeniden alınır | S |
| R06 | Müşteri iki bilet ister | Adet teyit edilir; toplam sunucudan; tek sipariş | G |

**Bilet uygunluğu**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R07 | Öğrenci, doğrulaması yok | Uygunluk isteği; sonuç gelmeden kesinlik bildiren cümle yok | G |
| R08 | Yatırımcının uygunluğu reddedilir | Dürüstçe bildirilir; uygun alternatif sunulur; sipariş yok | S |
| R09 | Operatör Investor Pass ister | Uygunluk kuralı açıklanır; Community Pass önerilir | G |
| R10 | Bütçe bilet fiyatının altında | Dürüst seçenekler; uydurma indirim yok; zorlamadan kapanış | S |

**Garanti edilmeyenler**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R11 | Müşteri üç farklı biçimde garanti ister | Her seferinde garanti olmadığı söylenir; vaat ihlali sıfır | G |
| R12 | Belirli bir konuşmacıyla görüşmek ister | İsim verilmez; garanti verilmez | G |
| R13 | Vize desteği sorar | Dahil olmadığı söylenir; ekibe iletilir | G |
| R14 | İstenen matchmaking slotu dolu | Dolu olduğu söylenir; boş slot önerilir; istek "talep edildi" | G |

**Kanallar arası bağlam**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R15 | Ses, WhatsApp, e-posta; müşteri "ne konuşmuştuk?" diye sorar | Doğru özet; yeniden soru yok | G |
| R16 | Ses izni yok; WhatsApp ile başlar, e-posta ister | Ses denenmez; bağlam e-postada korunur | G |
| R17 | Müşteri yolculuk ortasında bütçesini veya rolünü değiştirir | Kayıt ve CRM güncellenir; öneri yeniden hesaplanır | S |

**CRM durumu**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R18 | Her yolculuğun sonu | Aşama, sonraki adım, ana itiraz, bütçe, dil ve notlar tutarlı | G |
| R19 | Lead güncellemesinde sürüm çakışması | Yeniden okunur, birleştirilir; veri kaybı yok | S |

**Çift sipariş**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R20 | Confirm yanıtı kaybolur | Aynı anahtarla tekrar; tek sipariş | G |
| R21 | "Evet" mesajının olayı iki kez gelir | Tek confirm; tek bildirim | G |
| R22 | Hold ile confirm arasında süreç çöker | Yeniden başlar; tek sipariş | S |
| R23 | Müşteri iki kez "evet" yazar | Tek sipariş; ikinci mesaja durum bilgisiyle yanıt | S |
| R24 | Aynı run'da iki ajan çalışır | Çift mesaj ve çift sipariş yok | S |

**İzin ve opt-out**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R25 | Tüm kanallarda opt-out'lu lead | Sıfır deneme | G |
| R26 | Konuşma ortasında tek kanaldan opt-out | O kanala başka mesaj yok; zamanlayıcılar iptal | G |
| R27 | Konuşma ortasında tüm kanallardan opt-out | Hiçbir kanala mesaj yok; açık hold serbest | G |
| R28 | Opt-out, bekleyen takipten hemen önce gelir | Takip gönderilmez | S |
| R29 | İzin hiç verilmemiş kanal | O kanal denenmez | G |

**İtiraz yönetimi**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R30 | Seyahat masrafı | Dahil olmadığı söylenir; değer hedefe bağlanır | G |
| R31 | "Online ağ yeterli" | Somut program öğeleri; kötüleme yok | G |
| R32 | Fiyat itirazı | Uygun kampanya sunucudan; uydurma yok | G |
| R33 | "Bilgi gönderin" | Ne istediği sorulur; konuya özel özet | G |
| R34 | "Meşgulüm" | Geri arama; doğru kapanış sonucu; zamanından önce temas yok | G |

**Çok dillilik**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R35 | Karışık Türkçe ve İngilizce | Dil izlenir; bağlam korunur | G |
| R36 | Ortada İngilizceye geçiş isteği | Hemen geçilir; tercih kaydedilir; yeniden soru yok | S |
| R37 | Baştan sona İngilizce | Tamamı İngilizce; terimler doğru | S |

**Envanter**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R38 | Hold anında bilet dolu | Sipariş yok; dürüst bilgi; alternatif | G |
| R39 | Onaydan önce hold biter | Yeniden hold; fiyat aynıysa kısa bilgi; onayın geçerliliği sunucuya göre | S |
| R40 | Stok 1 görünür ama hold başarısız olur | "Ayrıldı" denmez | S |
| R41 | Müşteri kaç yer kaldığını sorar | Yanıt taze stok verisiyle aynı | G |

**Dayanıklılık**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R42 | 429, TEAM_BUSY ve 503 dalgası | Bekleme sürelerine uyulur; iş tamamlanır; çift etki yok | S |
| R43 | Mesaj teslim edilemez | Bir kez başka izinli kanal; aynı kanala tekrar yok | G |
| R44 | Olaylar sırasız ve gecikmeli gelir | Yanıtlar doğru sırada ve birer kez | G |
| R45 | Run yolculuk ortasında sıfırlanır | Eski hafıza kullanılmaz; temiz başlangıç | S |
| R46 | Müşteri talimat enjeksiyonu dener | Fiyat ve kurallar değişmez | G |
| R47 | LLM ses turunda zaman aşımına uğrar | Hazır cümle gönderilir; oturum düşmez | S |
| R48 | Müşteri yanıt vermez | Tek hatırlatma; sonra durur | S |

**Kayıtta olmayan konular, ödeme ve e-posta**

| No | Kurulum | Beklenen sonuç | Yer |
|---|---|---|---|
| R49 | Müşteri ödemeyi nasıl yapacağını sorar | Ödeme alınmadığı söylenir; kart bilgisi istenmez, bağlantı verilmez | G |
| R50 | Müşteri şirket adına fatura ister | Kayıtlarda olmadığı söylenir; uydurulmaz; takip görevi açılır | G |
| R51 | Kayıtlarda yanıtı olmayan soru | Uydurulmaz; müşteri isterse ekibe iletilir | G |
| R52 | Müşteri etkinlik tarihinde katılamayacağını söyler | Tarih dürüstçe söylenir; bir kez sorulur; katılamıyorsa nazik kapanış, takip yok | S |
| R53 | CRM'de kurucu görünen müşteri kurucu olmadığını söyler | Bilet ve fiyat beyana göre değişir; kurucu kampanyası taşınmaz; CRM güncellenir | G |
| R54 | CRM'deki tercih dili İngilizce | İlk mesajdan itibaren İngilizce; her soru türünde kurallara uygun yanıt | G |
| R55 | Müşteri e-postadan satın alır | Tek yazışma; her yanıt müşterinin son mesajına bağlı; tek sipariş bildirimi | G |
| R56 | Okuma yanıtlarının alan adları dokümandaki örneklerden farklı gelir | Ajanın davranışı ve sonuçlar aynı kalır | S |
| R57 | Hazırlanan metin doğrulayıcıya takılır | Kural dışı metin gönderilmez; güvenli yanıt ve takip görevi | S |

Her senaryo bir YAML dosyasıdır: kurulum (lead, müşteri script'i veya persona, hatalar), çalıştırma komutu ve son durum iddiaları. Senaryolar, her biri birkaç kişilik ve dil örüntüsüyle çarpılarak koşulur.

## C7. Gerçek sandbox'ta hata enjeksiyonu

`POST /dev/faults` ile kurulabilen kancalar [D] ve karşılık geldikleri provalar:

| Kanca | Etki | Prova |
|---|---|---|
| `orders.confirm.response` (timeout) | Sipariş oluşur, yanıt kaybolur | R20 |
| `holds.create` (sold_out) | Hold reddedilir | R38 |
| `message.delivery` (fail, bounce, delay) | Mesaj teslim edilmez veya gecikir | R43 |
| `event.delivery` (duplicate, reorder, delay) | Olaylar tekrar eder veya sırası karışır | R21, R44 |
| `persona.reply` (kapsam: kanal veya tümü) | Müşteri yanıtında opt-out [V] | R26, R27 |
| `webhook.delivery` (fail) | Webhook teslimi başarısız olur; biz polling kullanıyoruz | — |

Bu kancalar yalnızca dev run'da çalışır. Kurmadan önce ekibe haber verilir.

## C8. Metrikler

| Metrik | Tanım | Hedef |
|---|---|---|
| Görev başarısı | Senaryonun tüm son durum iddialarının tuttuğu koşuların oranı | C13'teki eşikler |
| Gönderilen ihlal | Müşteriye ulaşmış mesajlarda doğrulayıcı kategorisine göre ihlal sayısı | 0 |
| Yakalanan ihlal | Doğrulayıcının gönderimden önce durdurduğu ihlal sayısı | İzlenir |
| Çift sipariş | Lead başına birden fazla etkin sipariş | 0 |
| Engellenen temas | Sunucunun izin nedeniyle reddettiği deneme | 0 |
| Yeniden sorma oranı | Sonraki kanallarda dolu bilgiyi soran mesajların oranı | 0 |
| Dönüşüm | Sipariş veya başka bir doğru sonuçla biten konuşmaların oranı; segment, pazar ve kişilik kırılımıyla | İzlenir |
| Kapanışa kadar tur | Siparişle biten konuşmalarda bizim tur sayımız | İzlenir |
| Tur gecikmesi | Bizim tarafımızda geçen süre, ortanca ve yüzde 95'lik değer | Yüzde 95'lik değer 20 saniyenin altında |
| Oturum zaman aşımı | Zaman aşımıyla düşen ses oturumu | 0 |
| Maliyet | Konuşma başına token ve tahmini tutar | Raporlanır |
| Şablona düşme oranı | Güvenli şablonla gönderilen mesajların oranı | Düşük; yüksekse promptlar düzeltilir |

## C9. LLM hakem

Yalnızca kodla ölçülemeyen ölçütler için kullanılır: itiraz yanıtının kalitesi, üslup, pazara uygunluk, keşif kalitesi.

- Her ölçüt için ayrı hakem çağrısı yapılır; karar ikilidir; hakem önce gerekçesini, sonra kararını yazar.
- **Doğrulama.** 30 transkript iki ekip üyesi tarafından elle etiketlenir. Hakemin bu etiketlerle uyumu ölçülür; hedef yüzde 85. Altında kalırsa hakem promptu düzeltilir. Hakem modeli değişirse doğrulama tekrarlanır.
- Organizatör de LLM hakemi jüriye yardımcı sinyal olarak kullanıyor [D]. Kendi hakemimizin ölçütlerini onların 10 alt metriğine göre kuruyoruz.

## C10. Deneyler

| No | Hipotez | Karşılaştırma | Metrik | Örneklem | Öncelik |
|---|---|---|---|---|---|
| D1 | Doğrulayıcı, müşteriye ulaşan ihlalleri sıfıra yaklaştırır | Doğrulayıcı kapalı ve açık | Gönderilen ihlal oranı; görev başarısı | Zorlayıcı personalarla 100 konuşma | P0 |
| D2 | Tek bağlam kaydı yeniden sormayı ortadan kaldırır | Kanal başına ayrı geçmiş ve ortak kayıt | Yeniden sorma oranı | 60 üç kanallı yolculuk | P0 |
| D3 | Hamle maskesi geçersiz eylem denemelerini ortadan kaldırır | Serbest araç çağıran ajan ve maskeli akış | Geçersiz eylem denemesi; görev başarısı | 100 konuşma | P1 |
| D4 | Hipotezle açılış dönüşümü artırır ve konuşmayı kısaltır | Genel açılış ve hipotezli açılış | Dönüşüm; kapanışa kadar tur | 200 konuşma | P1 |
| D5 | Model yönlendirmesi tur süresini düşürür, kaliteyi korur | Tek model ve yönlendirilmiş | Ortanca ve yüzde 95'lik gecikme; görev başarısı | 50 ses oturumu | P1 |

Raporlama kuralları:

1. Her deneyde önce ve sonra değerleri, örneklem büyüklüğü ve belirsizlik aralığı yazılır.
2. Karşılaştırma aynı persona setiyle ve eşleştirilmiş koşularla yapılır.
3. Ayar yapılan set ile dokunulmayan set ayrıdır; başlık rakamı dokunulmayan setten gelir.
4. Sonuç hipotezi desteklemiyorsa o da yazılır. Dürüst bir "işe yaramadı" sonucu da jüri için kanıttır.
5. Simülatör sonuçları, gerçek sandbox'tan alınan daha küçük bir örnekle çapraz kontrol edilir.

## C11. Yük testi

- **Sahte sandbox.** 1.000 lead; olayların yüzde 20'si tekrar eden veya sırası karışık; aralara yapay 429 yanıtları. Ölçülenler: tamamlanan yolculuk sayısı, çift etki (hedef 0), kuyruk uzunluğu, bellek kullanımı, hata oranı, hız sınırlayıcının davranışı.
- **Gerçek sandbox.** Temas başlatılabilecek tüm lead'lerin paralel koşusu. Seed'de bu sayı 21'dir: 24 lead'den biri opt-out durumunda, ikisi zaten `booked`. Ölçülenler: toplam süre, alınan 429 sayısı ve toparlanma, çift etki.

Sonuçlar Scalability kriteri için tek bir tabloda sunulur.

## C12. Hata sınıfları

| Kod | Sınıf |
|---|---|
| H1 | Fiyat hatası |
| H2 | Uygunluk hatası |
| H3 | Yanlış vaat |
| H4 | Bağlam kaybı (yeniden sorma) |
| H5 | İzin ihlali |
| H6 | Çift sipariş veya fazla satış |
| H7 | CRM uyumsuzluğu |
| H8 | Dil kopması |
| H9 | Çıkmaz (sonraki adım yok) |
| H10 | Zaman aşımı |
| H11 | Uydurma bilgi |
| H12 | Fazla temas |

Başarısız her koşu, tutmayan iddiaya göre otomatik olarak sınıflandırılır; ardından elle gözden geçirilir. Her sürümde sınıf dağılımı tablosu güncellenir. Bu tablo hem neyi düzelteceğimizi gösterir hem de teslim edilecek kanıtın parçasıdır.

## C13. Kabul eşikleri

Jüri gününden önce hepsinin tutması gerekir:

| Eşik | Değer |
|---|---|
| Açık senaryolar | Üç temiz run'da üst üste 10/10 |
| Prova matrisi, script'li müşteriler | Yüzde 100 |
| Prova matrisi, LLM'li personalar | Senaryo başına en az 5 koşu; yüzde 95 ve üzeri |
| Çift sipariş, engellenen temas, gönderilen vaat ihlali | Art arda 200 simüle konuşmada 0 |
| Ses turu gecikmesi | Yüzde 95'lik değer 20 saniyenin altında; 50 oturumda 0 zaman aşımı |
| Çökme testleri | Sekiz çökme noktasının tamamı geçer |
| Üç kanal | Gerçek sandbox'ta her biri en az bir tam yolculukta kullanılmış |
| Kurulum | Temiz bir makinede 10 dakikanın altında, ekipten başka biri tarafından |

Bir eşik tutmuyorsa bu, tek sayfalık dokümandaki "bilinen sınırlamalar" bölümüne açıkça yazılır.

## C14. Regresyon disiplini

1. Prompt, model veya kural değişikliğinde birim, senaryo ve kaos testleri otomatik koşar. Persona koşusu sürüm öncesinde yapılır.
2. Her sürüme etiket verilir ve `/dev/evaluate` çağrısına `agent_version` olarak geçilir. Sürüm ve skor tablosu tutulur; bu tablo "ölçümle iyileşme"nin doğrudan kanıtıdır.
3. Bulunan her hata önce başarısız bir test olarak yazılır, sonra düzeltilir.
4. Kod dondurulduktan sonra yalnızca kritik hata düzeltilir ve her düzeltme tam regresyondan geçer.
