# Ek D: Demo, teslim ve jüri günü

Bu ek, sunumu ve teslimi hazırlayan kişi içindir. İşaretler ana plandaki gibidir. Metinde **[ölçülecek]** yazan her yer, ölçüm yapıldıktan sonra gerçek rakamla doldurulacak; tahmini veya uydurma rakam yazılmayacak.

## D1. Teslim listesi

Organizatörün istediği altı madde [D] ve bizdeki karşılıkları:

| No | İstenen | Bizdeki karşılığı | Hazır olduğu faz |
|---|---|---|---|
| 1 | Çalışan ürün ve kısa canlı demo | Köprü ve D3'teki akış | 10 |
| 2 | Kaynak kod veya erişilebilir uygulama | GitHub deposu, README ile kurulum | 9 |
| 3 | Tek sayfalık teknik açıklama ve bilinen sınırlamalar | `docs/TEK-SAYFA.md` (sınırlamalar aynı dosyada) | 9 |
| 4 | Seçilen track için ölçülebilir kanıt | Deney tabloları, çökme ve hata enjeksiyon raporu, sürüm ve skor tablosu | 8 |
| 5 | İncelenebilir lead durumu, olaylar ve sipariş sonuçları | Sitedeki CRM ve İletişim sayfaları, run raporu, iz kaydı | 7 |
| 6 | Agent Testing Lab'de ölçümlü en az bir açık test çalışması | Faz 5'te ilk koşu, Faz 6'da tamamı | 5 |

Track beyanımız: ana track'ler B ve C, kanıt katmanı D. A, karar motoru testleriyle karşılanır.

| Track | İstenen test edilebilir çıktı [D] | Kanıtımız |
|---|---|---|
| A | Bütçe veya segment değişince öneri tutarlı ve kurallara uygun değişir | Karar motorunun yönlü testleri; R01–R10 |
| B | Ses, WhatsApp, e-posta geçişinde bütçe, rol ve hedef yeniden sorulmaz | D2 deneyi; sc_04 ve sc_13; R15–R17 |
| C | Aynı komut iki kez çalışınca çift sipariş oluşmaz | Çökme testleri; R20–R24; canlı hata enjeksiyonu |
| D | Birden çok personada tekrarlanabilir test ve başarısızlık analizi | Prova matrisi; hata sınıfları tablosu; deneyler |

## D2. Tek sayfalık teknik açıklama taslağı

Bir A4 sayfayı geçmez. Bölümler:

1. **Ne yaptık.** İki cümle: Köprü nedir, kime ne satar, neyi farklı yapar.
2. **Nasıl çalışıyor.** Küçük bir şema ve dört fikir, her biri tek cümle: hamle maskesi, kanıt defteri, mutabakat döngüsü, satış salonu.
3. **Kanıt.** Tek tablo: açık senaryo skoru, prova matrisi geçme oranı, D1 ve D2 deneylerinin önce ve sonra değerleri, tur gecikmesi, konuşma başına maliyet. Tüm rakamlar ölçümden.
4. **Güvenlik ve uyum.** Tek host kuralı, her gönderimden önce izin kontrolü, yapay zekâ olduğunu söyleme, insana devir.
5. **Bilinen sınırlamalar.** Dürüst liste (aşağıda).
6. **Kurulum.** Üç komut.

Sınırlamalar için aday liste. Ölçümlerden sonra kesinleşecek:

- Kendi persona simülatörümüz organizatörün personalarının aynısı değildir; simülatördeki oranlar gizli senaryolardaki sonucu garanti etmez.
- Model çıktısı rastgelelik içerir; güvenilirlik doğrulayıcıya ve şablonlara dayanır. Şablona düşen mesajlar daha az kişiseldir.
- Yalnızca Türkçe ve İngilizce desteklenir.
- Ses kanalı metin tabanlıdır; gerçek konuşma tanıma ve seslendirme yoktur.
- Yerel depo tek düğümlüdür; birden çok sunucuya yayılmak için depo katmanının değişmesi gerekir.
- Tek bir LLM sağlayıcısına bağlıdır; kesintide LLM'siz mod yalnızca temel işlevi sürdürür.
- Takip aralıkları demo ölçeğinde kısaltılmıştır.
- Gerçek kişilere ulaşmak için ayrı izin, yargı alanı ve tele-pazarlama uyumu tasarımı gerekir; bu proje bunu kapsamaz [D].

## D3. Demo akışı

Hedef süre 3 dakika 40 saniye. Kural: canlı bölümde gerçek API çağrıları ve sandbox durumu gösterilir; hazır video veya yalnızca arayüz yeterli değildir [D].

Temel tasarım kararı: demonun canlı adımları müşterinin o an ne diyeceğine ve LLM'in hızına bağlı olmamalı. Bu yüzden lead_014 yolculuğunun konuşma kısmı sunumdan hemen önce gerçek sandbox'ta yürütülür ve ajan "confirm öncesinde dur" ayarıyla bekletilir. Sahnede kalan adımlar LLM gerektirmez ve saniyeler sürer.

| Süre | Ekranda | Söylenen | Canlı çağrı |
|---|---|---|---|
| 0:00–0:20 | Başlık | "Konuşan bir bot değil, söylediğini kanıtlayan ve kural çiğneyemeyen bir satış ajanı yaptık." | Arka planda ikinci bir lead için görüşme başlatılır |
| 0:20–1:00 | Sitede lead_014: ses transkripti, WhatsApp ve e-posta | "Elif yatırımcı garantisi sordu; Köprü garanti olmadığını söyledi. Uçuş masrafını sordu; dahil olmadığını söyledi. Üç kanalda hiçbir şeyi iki kez sormadı. Elif az önce onay verdi." | Sayfa canlı sandbox durumunu gösterir |
| 1:00–1:40 | Terminal ve sitede sipariş | "Şimdi siparişi açıyoruz ve aynı anda sunucunun yanıtını bilerek kaybettiriyoruz. Sunucu siparişi yazdı ama yanıt bize ulaşmadı. Köprü aynı anahtarla tekrar deniyor. Sonuç: tek sipariş." | Hata kancası kurulur; confirm çağrılır; tekrar; sitede tek sipariş |
| 1:40–2:05 | Denetim kaydı ve lead_016 | "Gizem tüm kanallarda iletişimi reddetmiş: sıfır deneme. Deniz'in ses izni yok: Köprü WhatsApp'tan başlamış." | Denetim kaydı okunur |
| 2:05–2:35 | Kanıt defteri | "Bu cümledeki fiyat şu quote'tan, bu cümle şu SSS kaydından. Kaynağı olmayan cümle gönderilmiyor." | Rapor sayfası |
| 2:35–3:15 | Ölçüm tablosu | Açık senaryo skoru, prova matrisi, D1 ve D2'nin önce ve sonra değerleri, gecikme ve maliyet [ölçülecek] | — |
| 3:15–3:30 | Arka plandaki görüşme | "Sunum sürerken şu görüşme canlı yürüdü." Yetişmediyse bu adım atlanır. | Sitede yeni transkript |
| 3:30–3:40 | Kapanış | Etki cümlesi ve tek cümlelik sınırlama | — |

Akılda kalması gereken an 1:00–1:40 arasıdır: kayıp yanıta rağmen tek sipariş. Çoğu ajan bu durumda ya çift sipariş açar ya da müşteriye yanlış bilgi verir.

## D4. Demo hazırlığı

**Ön ısıtma (sunumdan 15 dakika önce)**

1. Demo için kullanılacak run'ın temiz olduğu doğrulanır.
2. lead_014 yolculuğu çalıştırılır: ses görüşmesi, WhatsApp özeti, e-posta teklifi, hold ve müşterinin açık onayı. Ajan confirm öncesinde durur.
3. lead_009 ve lead_016 için koşu yapılır; denetim kaydı kontrol edilir.
4. Rapor sayfası üretilir; kanıt defterinde gösterilecek cümle seçilir.
5. Hata kancası komutu ve confirm komutu hazır bekler.

**Yedek planlar**

| Sorun | Yedek |
|---|---|
| Hold süresi sahnede dolmuş | Ajan yeniden hold alır; bu da gösterilecek bir özelliktir |
| Müşteri ön ısıtmada onay vermedi | Aynı adımlar yedek lead ile tekrarlanır; iki lead önceden hazırlanır |
| Ağ kesintisi | İkinci bağlantı (telefon üzerinden) |
| LLM sağlayıcısında sorun | Canlı bölüm LLM gerektirmez; arka plandaki görüşme atlanır |
| Sandbox çok yavaş | Canlı bölüm tek çağrıya indirilir; kalan kısım sitedeki mevcut durumdan anlatılır |
| Her şey çöktü | Önceden alınmış ekran kaydı, yalnızca son çare olarak ve nedenini söyleyerek |

**Düzen ve roller**

- Ekranın solunda terminal (büyük yazı, sade iz çıktısı), sağında site.
- Üç rol: anlatan, klavyedeki, süreyi tutan.
- Üç zamanlı prova; biri bilerek ağ kesintisiyle.
- Hangi run'ın kullanılacağı ve ekran paylaşımının nasıl yapılacağı organizatöre sorulur (ana plan, Bölüm 12, soru 12).

## D5. Jüri soruları

Kısa ve dürüst yanıtlar. Rakam gereken yerlerde ölçülmüş değer kullanılır.

| Soru | Yanıtın özü |
|---|---|
| LLM'in uydurmasını nasıl engelliyorsunuz? | Üç katman: model yalnızca geçerli hamlelerden seçer, yalnızca sunucudan gelen kartlarla yazar ve metin gönderilmeden denetlenir. Fiyatı model yazmaz. D1 deneyinin sonucu: [ölçülecek]. |
| Müşterinin gerçekten "evet" dediğinden nasıl emin oluyorsunuz? | Bilet ve fiyat geri okunur; yalnızca o soruya verilen koşulsuz yanıt sayılır. Sunucunun onay kaydı ikinci güvencedir. |
| Gizli senaryoda fiyat değişirse? | Her yanıttaki iş sürümü izlenir. Eski quote kullanılmadan önce kontrol edilir; değiştiyse yeni fiyat söylenir ve onay yeniden alınır. |
| Aynı olay iki kez gelirse veya ajan çökerse? | Olay yalnızca "şu lead'e bak" sinyalidir. Her yan etkinin adımdan türeyen bir anahtarı ve önceden kaydedilmiş metni vardır. Sekiz çökme noktası test edildi. |
| Opt-out'a uyumu nasıl garanti ediyorsunuz? | Her gönderimden hemen önce izin taze okunur; kendi tespitimiz sunucudan daha kısıtlayıcı olabilir; opt-out tüm zamanlayıcıları iptal eder. Denetim kaydında sıfır engellenen deneme. |
| Neden serbest bir agent değil? | Buradaki hatalar pahalı ve geri alınamaz; adımlar önceden bilinir. LLM'i dil ve seçim için kullanıyoruz, kuralları kod uyguluyor. D3 deneyinin sonucu: [ölçülecek]. |
| 1.000 personada nasıl davranır? | Lead başına sıra, uyarlanabilir hız sınırı ve geri basınç. Yük testi sonucu: [ölçülecek]. Darboğaz LLM çağrıları ve sandbox hız limitidir. |
| Maliyet ve gecikme? | Konuşma başına maliyet ve tur gecikmesi: [ölçülecek]. |
| Gerçek dünyada kullanılabilir mi? | Bu bir sandbox çalışması. Gerçek kullanım için ayrı izin, yargı alanı ve tele-pazarlama uyumu gerekir. Mimaride izin kapısı, denetim kaydı ve insana devir hazır. |
| En zayıf yanınız? | Kendi müşteri simülatörümüz organizatörünkiyle aynı değil; tek LLM sağlayıcısına bağlıyız; depo tek düğümlü. |

## D6. Jüri günü çalışma kitabı

**Bir gün önce**

- Ek C, Bölüm 13'teki kabul eşikleri tek tek işaretlenir. Tutmayanlar sınırlamalar listesine yazılır.
- Anahtarlar ve kotalar kontrol edilir: sandbox anahtarı, yedek sandbox anahtarı, LLM anahtarı ve LLM kullanım kotası.
- Yedek bağlantı denenir.
- Roller dağıtılır.

**Üç saat önce**

- Kod dondurulur.
- Temiz bir makinede kurulum yapılır.
- Tam regresyon koşulur.
- Zamanlı prova yapılır.

**Otuz dakika önce**

- `doctor` komutu: anahtar, erişim, run kimliği, saat, LLM bağlantısı.
- Ön ısıtma (D4).
- İkinci terminal ve rapor sayfası hazır.

**Gizli senaryo değerlendirmesi sırasında** [B2]

- Çalışma modu organizatörün talimatına göre seçilir.
- Yalnızca tek bir ajan örneği çalışır.
- Geliştirme araçları (hata kancası, skorlama, sıfırlama) çalıştırılmaz.
- Ajan çalışırken koda ve yapılandırmaya dokunulmaz.
- İz kaydı açıktır; bir sorun olursa kanıt oradan çıkarılır.

**Sorun olursa**

| Belirti | İlk hamle |
|---|---|
| 401 yanıtları | Anahtar kontrol edilir; yedek anahtara geçilir |
| Sürekli 429 | Eşzamanlılık 1'e indirilir |
| LLM hataları | Yedek modele, o da olmazsa LLM'siz moda geçilir |
| Ajan takıldı | Yeniden başlatılır; mutabakat döngüsü kaldığı yerden sürer, çift etki oluşmaz |
| Yanlış run | `doctor` ile run kimliği doğrulanır |
| Beklenmeyen hata kodu | Ajan o lead için durur ve sonuç bildirmez; iz kaydı incelenir |

## D7. Sunum dili

Söylediklerimiz:

- Ölçtüğümüz rakamlar ve nasıl ölçtüğümüz.
- Sınırlamalarımız.
- "Sandbox'ta" ve "kendi simülatörümüzde" ayrımı.

Söylemediklerimiz:

- Ölçmediğimiz bir iyileşme.
- Gerçek dünyadaki dönüşüme dair iddia.
- Kaynağı olmayan pazar büyüklüğü veya istatistik.
- "Hiç hata yapmaz" gibi mutlak ifadeler. Doğrusu: hangi hataları mimari olarak engellediğimiz ve hangilerini ölçtüğümüz.

Etki anlatımı. Küçük bir satış ekibi için değişen dört şey:

1. Her lead'e aynı gün, izinli olduğu kanaldan ulaşılır.
2. Her temas CRM'e kendiliğinden düşer; kimse not girmek zorunda kalmaz.
3. İzin ihlali ve yanlış vaat riski kişinin dikkatine değil, sisteme bağlıdır.
4. İnsan yalnızca gerçekten gereken yerde devreye girer ve devraldığında özet hazırdır.

Zaman tasarrufu için rakam verilecekse varsayımları da gösterilir (konuşma sayısı ve kişi başına düşen süre) ve bunun bir tahmin olduğu söylenir.
