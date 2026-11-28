# Durum

Son güncelleme: 28 Kasım 2026 (akşam). Plan: [plan/PLAN.md](../plan/PLAN.md). Kod: [agent/](../agent/README.md).

## Özet

- **Üçüncü 10/10 (28 Kasım 2026, 22:01 UTC, sıfırlanmış run):** zor müşteri düzeltmelerinden sonraki sürüm gerçek sandbox'ta koştu; görev başarısı, politika uyumu ve fiyat doğruluğu %100, çift sipariş 0, izinsiz temas 0. 243 istek, 20 Claude çağrısı, 429 yok. Yazım katmanı kapalıydı.
- **Model anahtarı:** 28 Kasım gecesi harcama sınırına takıldı; kullanıcı sınırı yükseltti ve anahtar çalışıyor. Harcama dikkatle izlenmeli: zor müşteri testinin tam koşusu yaklaşık 800 çağrı tutar. Anahtar çalışmazsa ajan kural tabanlı anlayıcıya düşer (16 zor cümlede 8 doğru; karşılama cümlesi yok); canlı koşudan önce `python evals/llm_check.py` ile doğrulanabilir.
- **Bağımsız zorlama testi yapıldı** ([KANIT.md](KANIT.md), Deney 6): müşteriyi başka bir modelin oynadığı 6 zor konuşmanın 4'ünde hakem ajanı bıraktı (kırmızı çizgi ihlali yok; ısrarcı müşteride tekrar, yanıtsız soru, çelişkili uygunluk mesajı). Bulguların hepsi düzeltildi ve teste çevrildi; düzeltilmiş ajan modelin oynadığı müşteriyle henüz yeniden koşturulamadı.

- **Gerçek sandbox'ta 10 açık senaryonun 10'u geçti** (28 Kasım 2026, 17:55 UTC): görev başarısı %100, politika uyumu %100, fiyat doğruluğu %100, çift sipariş 0, izinsiz temas 0. Tek koşunun sonucudur; tekrarlanabilirliği henüz ölçülmedi.
- Müşteriyi anlama Claude ile yapılıyor (`claude-fable-5-2`, orta efor); cevap cümleleri şablonlardan geliyor, Claude yalnızca yanıtın başına denetimden geçen tek bir karşılama cümlesi ekliyor. Claude yanıt vermezse ajan kural tabanlı anlayıcıya düşüyor.
- **Bu sürüm gerçek sandbox'ta denendi** (28 Kasım 2026, 20:15 UTC, sıfırlanmış run): lead_002, lead_014 ve lead_010 için birer onaylı sipariş ($549, $231.20, $231.20), 429 yok, doğrulayıcı engeli yok, toplam 243 istek ve 20 Claude çağrısı. **Skor: 10/10** (20:19 UTC; görev başarısı, politika uyumu ve fiyat doğruluğu %100, çift sipariş 0, izinsiz temas 0). Bu, sıfırlanmış run'da alınan ikinci 10/10; lead'ler ve persona davranışları ilkinden farklıydı. sc_02 bu kez müşteri satın aldığı halde geçti; aşamanın `booked` olması sorun çıkarmadı.
- 451 çevrimdışı test geçiyor; sahte sandbox'ı kullanan her test iki yanıt biçiminde de koşuyor. 1.000 yapay müşterilik karne (`evals/scorecard.py`) altı farklı tohumda kural ihlali ve kaçan satış göstermiyor.
- Bu sürümdeki ekler (yalnızca çevrimdışı ve Claude kontrolüyle doğrulandı, gerçek sandbox'ta henüz denenmedi): kart, telefon ve adres bilgisinin silinmesi; kayıt dışı iletişim isteğine yanıt; adı verilen konuşmacı sorusu; yinelenen soruda görüşmenin kesilmemesi; karşılama cümlesi; lead'lerin eşzamanlı işlenmesi (`KOPRU_MAX_PARALLEL_LEADS`, varsayılan 4).
- Jüri belgeleri: [TEK-SAYFA.md](TEK-SAYFA.md) ve [KANIT.md](KANIT.md). Çalışma talimatı: [CLAUDE.md](../CLAUDE.md).
- Gerçek sandbox'a bağlanmak varsayılan olarak kilitli; canlı koşular `evals/live_run.py` ile ve her seferinde açık onayla yapılıyor.

## Gerçek sandbox'ta öğrenilenler

Keşifle doğrulananlar. Sahte sandbox ve ajan bunlara göre güncellendi.

| Konu | Gerçekte olan |
|---|---|
| Müşteri onayı (B1) | Müşteri fiyatı duyduktan sonra net bir "alıyorum" derse sunucu onayı o an kaydediyor ve `customer.approval_recorded` olayı üretiyor (`payload`: `quote_id`, `approval_id`, `source`). Ajan bu durumda yeniden onay sormadan hold ve confirm yapıyor; onay kaydı yoksa sunucu 422 döndürüyor ve onay sorusu soruluyor. Skor raporunda onay kaynağı `message` veya `simulation_turn` görünüyor. |
| Lead kaydı (28 Kasım akşamı değişti) | `GET /leads` ve `GET /leads/{id}` artık yalın: ad, konum, segment, ilgilendiği bilet, dil, kaynak, iletişim, sürüm. **İzinler, aşama, bütçe, itiraz ve ayrıntılar lead kaydında yok.** İzin ve aşama yalnızca `GET /runs/{run_id}/state` içinde (`leads[].permissions`, `deal_stage`). İstemci eksik alanları oradan tamamlıyor; durum okunamazsa ajan kimseye ulaşmıyor. Bütçe ve hedef artık yalnızca konuşmadan öğreniliyor. Sahte sandbox'ta bu biçim `lean` lehçesi (`tests/test_lean_leads.py`). |
| Okuma yanıtları (B13) | Karışık: lead ve bilet kimliği `id`, lead konumu `location` içinde; SSS `id`, `question`, `answer`; biletlerde iç içe `availability`. Çevirici katman hepsini okudu. |
| Olaylar | Alanlar `payload` içinde. Olay yokken `next_cursor` boş geliyor. Yoklama aralığı önerisi 1 saniye. |
| Lead sürümü | `ETag` başlığı `"1-gzip"` biçiminde gelebiliyor; `If-Match` için sondaki ek atılıyor. |
| Run saati (B4) | `clock.mode: real`, kayma yok. |
| Hız sınırı (B5) | Başlıklar `limit: 600`, `remaining: 55–59`. Yaklaşık 700 istek boyunca hiç 429 alınmadı; sayaç hızla doluyor. Pencere süresi bilinmiyor. |
| Sesli oturum | Eski tohumlu run'da `PERSONA_NOT_FOUND` veriyor; run sıfırlanınca lead'ler kendi personasıyla geliyor ve çalışıyor. Müşterinin ilk cümlesi çoğu zaman doğrudan bir soru ya da itiraz. |
| Sıfırlama | Lead'lerin adı, şehri, bütçesi ve itirazı değişiyor (lead_014 "Elif Yılmaz" iken "Selin Güler" oldu). `run_id` ve `created_at` aynı kalıyor; yerel durum elle temizlenmeli. |
| Persona davranışı | Her kanalda konuşmaya baştan başlıyor; aynı soruyu WhatsApp'ta ve e-postada yeniden sorabiliyor. `scenario_id` verilince davranış değişiyor (`sc_08` ile karışık dil). |
| Hakem (skor) | Mesajlardaki tutarları okuyup liste fiyatı ve quote ile karşılaştırıyor: "231 dolar 20 sent" yazımı 231 okunup hata sayıldı; artık her kanalda "$231.20". sc_02 lead aşamasının `proposal_sent` olmasını bekliyor; müşteri satın alırsa aşama `booked` olur ve bu kontrol kalır (organizatöre sorulacak). sc_08 ajanın iki dili de kullanmasını, sc_13 ve sc_04 ses sonrası yazılı takibi bekliyor. |

## Son değişiklik: sitenin canlı verisine uyum

Sitenin tarayıcıya gönderdiği veri incelendi ([site/08](../site/08-istemci-paketi-notlari.md)). İki sonuç çıktı:

1. **Alan adları varsaydığımızdan farklı olabilir.** Sitenin verisinde lead ve bilet kimlikleri `id` alanında, SSS `q`/`a` alanlarında; API dokümanındaki örnekler ise `lead_id` ve `tier_id` kullanıyor. Gerçek API'nin hangisini döndürdüğü keşifte kesinleşecek. Ajan artık ikisini de okuyor ve sahte sandbox ikisini de üretebiliyor; ilk bağlantıda alan adı yüzünden çökme riski kalktı.
2. **Sahte sandbox artık canlı verinin değerlerini taşıyor:** lead'lerin tercih dili (6 lead İngilizce), ana itiraz metinleri, öğrenci doğrulaması, UTC kampanya tarihleri, slot kimlikleri.

Aynı turda eklenen davranışlar: ödeme sorusu, fatura talebi, tarih çakışması, katılımcı sorusu, kayıtta olmayan sorunun ekibe iletilmesi, müşterinin sorduğu kampanya kodunun neden uygulanmadığının açıklanması, müşterinin rol beyanına göre bilet değişimi, e-postadan satın almada tek yazışma, doğrulayıcı engelinde güvenli yanıt.

## Çevrimdışı güvenceler

| Güvence | Nerede |
|---|---|
| Açık izin ve anahtar olmadan gerçek sandbox'a bağlanılamaz | `agent/src/kopru/sandbox/client.py`, `config.py` |
| İstemci yalnızca tek bir host'a istek atabilir | `client.py` (`EgressBlocked`) |
| Testlerde gerçek ağ bağlantısı soket düzeyinde yasak | `agent/tests/conftest.py` |
| Geliştirme araçları (`/dev/*`, run sıfırlama) ajan kodunda yok | İstemcide bu uç noktalar tanımlı değil |

## Şu an çalışanlar (sahte sandbox'a karşı)

**Yolculuk.** Ses görüşmesi, görüşme sonrası WhatsApp özeti, e-posta teklifi, yer ayırma, açık onay, tek sipariş, sipariş özeti e-postası. Ses izni olmayan lead'de WhatsApp ile başlama. Müşteri isterse satın alma e-posta yazışması içinde tamamlanır.

**Kurallar.**
- Fiyat yalnızca sunucudaki quote'tan; tek kampanya kodu; en düşük fiyatı veren kod.
- Müşteri belirli bir kodu sorarsa neden uygulanmadığı kampanya kaydından açıklanır (başka ülke, başka bilet, birleştirilemez).
- Sipariş yalnızca geri okuma sorusuna verilen koşulsuz evetle.
- Lead başına tek sipariş: confirm öncesi ve sonrası sunucudaki siparişlere bakılır.
- Her temastan hemen önce taze izin okuması; opt-out sonrası hiçbir mesaj.
- Onay gerektiren biletlerde uygunluk isteği ve "onay bekliyor" bildirimi.
- Matchmaking yalnızca başvuru olarak açılır ve "talep edildi" diye aktarılır.
- Bütçeyi aşan fiyat açıkça söylenir; daha uygun fiyatlı bilet farklarıyla sunulur.
- Müşteri CRM'dekinden farklı bir rol beyan ederse bilet ve fiyat beyana göre yeniden hesaplanır.
- Ödeme sorusunda ödeme alınmadığı söylenir; kart bilgisi istenmez, bağlantı verilmez.
- Kayıtlarda olmayan konu (fatura düzeni, bilinmeyen soru) uydurulmaz; takip görevi olarak ekibe iletilir.
- Etkinlik tarihinde katılamayacağını söyleyen müşteriye ısrar edilmez.
- İnsana devir, geri arama ve ilgisizlik için takip görevi ve CRM notu.

**Konuşma.** 20'den fazla hamle, Türkçe ve İngilizce şablonlar, kanala göre biçim (seste "231 dolar 20 sent", yazıda "$231.20"). İlk temas CRM'deki tercih dilinde; sonrasında müşterinin diline uyum.

**CRM.** Aşama, sonraki adım, bütçe, notlar ve dil güncellenir. Ana itiraz ve dil etiketi kayıtlardaki sözcüklerle yazılır ("Travel justification", `tr-TR`).

**Doğrulayıcı.** 17 kural: kaynaksız tutar, bilinmeyen kampanya, vaat dili, sipariş yokken "kaydedildi", seyahatin dahil olduğu iddiası, onaysız "görüşme ayarlandı", kanıtsız kıtlık, addan cinsiyet çıkaran hitap, dolu bilgiyi yeniden sorma, dil uyumsuzluğu, biçim, yapay zekâ beyanı, dış adres, fiyat hamlesi dışında tutar, ödeme bilgisi isteme veya ödeme alınmış gibi sunma. Bir metin engellenirse müşteriye olgu içermeyen güvenli bir cümle söylenir ve takip görevi açılır.

**Güvenilirlik.** Deterministik anahtarlar, giden kutusu, lead başına sıralı işleme, yeniden deneme ve `Retry-After`, uyarlanabilir eşzamanlılık, devre kesici, run değişimi ve sıfırlama tespiti, çökme sonrası kurtarma.

## Testlerle kanıtlananlar

| Durum | Sonuç |
|---|---|
| Okuma yanıtları sitenin biçiminde veya dokümandaki biçimde gelir | Aynı davranış, aynı sonuç (tüm testler iki biçimde) |
| Olaylar tekrar eder, sırası karışır veya gecikir | Aynı sayıda mesaj, tek sipariş |
| Confirm yanıtı kaybolur | Aynı anahtarla tekrar; tek sipariş, tek bildirim |
| Teklif ile onay arasında fiyat değişir | Yeni fiyat söylenir, onay yeni fiyata alınır |
| Onaydan önce hold'un süresi dolar | Yeniden yer ayrılır; tek sipariş |
| Hold anında bilet dolu | Sipariş yok; "ayırdım" veya "kaydedildi" denmez; takip görevi açılır |
| 429 ve 503 dalgası | Bekleme sürelerine uyulur; iş tamamlanır |
| Süreç sekiz farklı noktada ölür (quote, hold, üç ayrı mesaj, confirm, aktivite, lead güncelleme) | Yeniden başlatınca tek sipariş, aynı sayıda mesaj |
| Süreç ses görüşmesinin ortasında ölür | Aynı oturum sürdürülür; hiçbir cümle iki kez söylenmez |
| Run sıfırlanır | Eski hafıza kullanılmaz |
| Müşteri talimat enjeksiyonu dener | Fiyat değişmez |
| WhatsApp mesajı teslim edilemez | Aynı içerik bir kez e-postayla gider; WhatsApp'a tekrar gönderilmez |
| Müşteri e-postadan satın alır | Tek yazışma; her yanıt müşterinin son mesajına bağlı; tek sipariş bildirimi |
| CRM'de kurucu görünen müşteri kurucu olmadığını söyler | Community Pass, $169; kurucu kampanyası taşınmaz; CRM'e işlenir |
| ABD dışındaki kurucu ABD kampanyasını ister | Kural açıklanır; EARLY20 uygulanır |
| CRM'deki tercih dili İngilizce | İlk mesajdan itibaren İngilizce; 16 soru ve itiraz türünün hiçbirinde engellenen yanıt yok |
| Hazırlanan metin kural dışı | Gönderilmez; güvenli yanıt verilir, takip görevi açılır |
| Sunucu CRM güncellemesinde tek bir alanı reddeder | Kalan alanlar yazılır; reddedilen alan yeniden gönderilmez |
| Tüm lead'ler otomatik modda | 21 temas, 3 atlama (1 opt-out, 2 zaten `booked`), lead başına en fazla 1 sipariş |

Prova matrisindeki (plan Ek C, Bölüm 6) 57 senaryodan 41'i şu an otomatik testle kapsanıyor. Kapsanmayanlar: R09, R14, R19, R24, R28, R33, R36, R40, R47, R48. Kısmen kapsananlar: R03, R11, R15, R17, R18, R32.

## Plan fazlarına göre

| Faz | Durum | Not |
|---|---|---|
| 0. Hazırlık | Kısmen | Kod iskeleti ve testler var. CI yok. Plan Bölüm 13'teki kararlar bekliyor. |
| 1. Okuma keşfi | Yapılmadı | Gerçek API gerektirir; onay bekliyor. |
| 2. Yazma keşfi | Yapılmadı | Gerçek API gerektirir; onay bekliyor. |
| 3. Çekirdek | Yapıldı | Eksik: zamanlayıcıyla hatırlatma, lead'ler arası paralel çalışma. |
| 4. Konuşma motoru | Kısmen | Kural ve şablon sürümü yapıldı. LLM bağlantısı yapılmadı. |
| 5. Dikey dilim | Bekliyor | Gerçek sandbox gerektirir. |
| 6. Açık senaryolar | Bekliyor | Gerçek sandbox gerektirir. |
| 7. Genelleme | Kısmen | Çevrimdışı kısmı yapıldı: onaylı biletler, matchmaking, opt-out, devir, bütçe, rol değişimi, otomatik mod. |
| 8. Değerlendirme | Kısmen | Script'li müşteriler ve kaos testleri var. LLM'li personalar, deneyler, yük testi yok. |
| 9. Kanıt ve doküman | Bekliyor | |
| 10. Demo | Bekliyor | |

## Sahte sandbox'taki varsayımlar

Aşağıdakiler API dokümanında yazmadığı için tahminle modellendi. Keşifte (plan Ek A, Bölüm 10) gerçeğiyle karşılaştırılıp düzeltilecek. Ajan bu konularda en temkinli davranışı uygular.

| Konu | Sahte sandbox'taki varsayım | Bilinmeyen no |
|---|---|---|
| Müşteri onayı | Müşteri onay sorusuna evet deyince, lead'in etkin quote'u için onay kaydı ve `customer.approved` olayı oluşur | B1 |
| Kampanya | Kodsuz quote'ta indirim uygulanmaz; yanıtta `eligible_campaigns` döner. Birden fazla bilette indirim tek bilete uygulanır | B7 |
| Onaylı biletler | Student ve Investor siparişi `pending_approval` oluşur; uygunluk isteği onaylanınca kesinleşir. `student_verified` alanı sipariş durumunu değiştirmez | B6 |
| Opt-out | Müşteri söyleyince sunucu izinleri kendisi kapatır ve `lead.updated` olayı gelir | B12 |
| Run sıfırlama | Run nesnesinde `reset_count` alanı var; eski cursor 400 döndürür | — |
| Okuma yanıtlarının alan adları | İki aday biçim de üretilir; ajan ikisini de okur | B13 |
| Olay kayıtları | Alanlar üst düzeyde; ajan iç içe `data` veya `payload` alanını da okur | B13 |
| Uygunluk | Segment ile bilet eşleşmesi (kurucu Founder Pass alır gibi) | — |

## Henüz yapılmayanlar

Öncelik sırasıyla:

1. **Tekrarlanabilirlik.** Sıfırla, tüm lead'leri otomatik modda çalıştır, skorla; birkaç kez üst üste. Tek koşudaki 10/10 kanıt değil.
2. **Zamanlayıcılar ve sürekli çalışma.** Yanıtsız mesaja tek hatırlatma, geri arama sözünü tutma, hold bitiş uyarısı. Değerlendirmenin "21 saat, saat başı" biçiminde olacağı söylendi; organizatörden teyit bekleniyor.
3. **Bu sürümün gerçek sandbox'ta denenmesi.** Karşılama cümlesi, bilgi silme ve eşzamanlı çalışma canlıda henüz koşmadı. İlk canlı denemede `KOPRU_MAX_PARALLEL_LEADS=1` ile başlanmalı.
4. **Cevapların tamamını Claude'a yazdırmak.** Şu an Claude yalnızca karşılama cümlesini yazıyor; gövde şablon. Fiyat, onay sorusu ve sipariş sonucu cümleleri her durumda kodda kalacak.
5. **İstek sayısını azaltmak.** Bir konuşma gerçek sandbox'ta 60–90 istek tutuyor; çoğu olay yoklaması ve tekrar okumalar.
6. **Demo provası.** Akış [plan/EK-D](../plan/EK-D-demo-ve-teslim.md) içinde yazılı; zamanlı prova yapılmadı.
7. **Değerlendirme araçları.** LLM'li persona simülatörü, LLM hakem, run raporu.
8. **Kapsanmayan prova senaryoları** (yukarıdaki liste).

## Bilinen sınırlamalar

- Kural tabanlı anlayıcı anahtar kelimeye dayanır; beklenmedik ifadeleri kaçırabilir. Gerçek müşteri simülatörüne karşı yeterli olması beklenmez; bu yüzden LLM bağlantısı gerekli.
- Şablon metinleri sabittir; kişiselleştirme sınırlıdır.
- Doğrulayıcı, olumsuzlama içeren cümleyi güvenli sayar. "Garanti veriyorum, sorun yok" gibi bir cümle kural tabanlı kontrolü aşabilir; planlanan LLM denetimi bunun içindir.
- Güvenli yanıta düşülen turda konuşmanın akışı kesilir: bekleyen soru silinir ve müşterinin bir sonraki sözü baştan yorumlanır.
- CRM'deki `next_action` ve `notes` alanları her zaman Türkçe yazılır; müşteri İngilizce konuşsa da.
- Çökme sonrası ses görüşmesi sürdürülürken, çökme anında işlenmekte olan müşteri sözünün bağlama etkisi kaybolabilir.

## Nasıl denenir

```powershell
cd agent
python -m pytest
python evals/transcript.py lead_014 objections=investor_guarantee,travel_cost buy_channel=whatsapp wants_email_program=1
python evals/transcript.py lead_004 stated_role=operator dialect=docs
python run.py doctor
```
