# Durum

Son güncelleme: 29 Kasım 2026. Plan: [plan/PLAN.md](../plan/PLAN.md). Kod: [agent/](../agent/README.md).
Ölçümler ve nasıl yeniden üretilecekleri: [KANIT.md](KANIT.md). Jüri için özet: [TEK-SAYFA.md](TEK-SAYFA.md).

## Özet

- **Gerçek sandbox:** 10 açık senaryoda, beş ayrı sıfırlanmış run'da 10/10 (28 Kasım 2026 17:55, 20:19, 22:01; 29 Kasım 2026 05:31 ve 06:20 sonrası UTC). Kayıtlar: [skor-kayitlari.md](skor-kayitlari.md). Beş koşuda da müşteriler tek tek, hedefli modda çalıştırıldı. Ayrıca açık senaryoların dışındaki iki müşteri (`lead_022`, `lead_019`) senaryo numarası verilmeden çalıştırıldı; ikisinde de doğru bilet, doğru fiyat ve tek sipariş. Bu ikisini Test Lab puanlamaz.
- **29 Kasım'daki düzeltmeler** (üç denetçinin iki turu, ekip arkadaşının kör testi ve iki PR'ı) hem çevrimdışı hem canlı doğrulandı; beşinci 10/10 koşusu `8819f48` ile alındı. **Ondan sonraki değişiklikler** (yayımlanmış kurallar için uçtan uca konuşmalar ve kural tabanlı anlayıcı düzeltmeleri, [KANIT.md](KANIT.md) Deney 10) yalnızca çevrimdışı doğrulandı: 807 test, üç tohumda 1.000 müşterilik karne ve 1.600 konuşmalık tekrar turu temiz. Otomatik mod ve eşzamanlı çalışma gerçek sandbox'ta hâlâ denenmedi.
- **Müşteriyi anlama** Claude ile (`claude-fable-5-2`, orta efor). Cevap cümleleri şablonlardan gelir; Claude yalnızca başa, denetimden geçen tek bir karşılama cümlesi ekler. Claude'a ulaşılamazsa ya da `anthropic` paketi kurulu değilse ajan kural tabanlı anlayıcıyla devam eder (16 zor cümlede 12 doğru; Claude 16/16, 29 Kasım sabahı ölçüldü).
- **Gerçek sandbox varsayılan olarak kilitli.** Canlı koşular `evals/live_run.py` ile ve her seferinde kullanıcının açık onayıyla yapılır.
- **Model anahtarı:** 28 Kasım gecesi harcama sınırına takıldı, sınır yükseltildi. Zor müşteri testinin tam koşusu yaklaşık 800 çağrı tutar; maliyetli işten önce sayı söylenip onay alınır.

## Gerçek sandbox'ta öğrenilenler

Keşifle doğrulananlar. Sahte sandbox ve ajan bunlara göre güncellendi.

| Konu | Gerçekte olan |
|---|---|
| Lead kaydı (28 Kasım akşamı değişti) | `GET /leads` ve `GET /leads/{id}` yalın: ad, konum, segment, ilgilendiği bilet, dil, kaynak, iletişim, sürüm. İzinler, aşama, bütçe, itiraz ve ayrıntılar lead kaydında yok. İzin ve aşama yalnızca `GET /runs/{run_id}/state` içinde. İstemci eksik alanları oradan tamamlar; durum okunamazsa izin "bilinmiyor" sayılır, eski izin kullanılmaz, o uyanış ertelenir ve müşteri yeniden denenir (kalıcı olarak susturulmaz). Sahte sandbox'ta bu biçim `lean`. |
| Sözleşme güncellemesi (29 Kasım sabahı okundu) | Uç nokta listesi aynı (63). Lead kaydının yalın biçimi artık sözleşmede de yazıyor; yeni alanlar `also_speaks`, `consent_source`, `location.state` ve `location.time_zone`. Olay listesine `customer.approval_recorded` ve `consent.revoked` eklenmiş. `consent.revoked` olayının içeriği gözlenmedi; ajan içeriğe bakmaz, olayı "bu müşteriye bak" sinyali sayar ve güncel izni `/state` üzerinden okur (testi var). Sahte sandbox opt-out'ta bu olayı da yayımlar. |
| Müşteri onayı | Müşteri fiyatı duyduktan sonra net bir "alıyorum" derse sunucu onayı o an kaydeder ve `customer.approval_recorded` olayı üretir (`payload`: `quote_id`, `approval_id`, `source`). Ajan bu durumda yeniden sormadan yer ayırır ve siparişi açar; onay kaydı yoksa sunucu 422 döndürür ve ajan bileti ve fiyatı geri okuyup sorar. |
| Diğer okuma yanıtları | Karışık: bilet kimliği `id`, biletlerde iç içe `availability`; SSS `id`, `question`, `answer`. Çevirici katman (`sandbox/normalize.py`) hepsini tek biçime indirir. |
| Olaylar | Alanlar `payload` içinde. Olay yokken `next_cursor` boş gelir. Önerilen yoklama aralığı 1 saniye. |
| Lead sürümü | `ETag` başlığı `"1-gzip"` biçiminde gelebilir; `If-Match` için sondaki ek atılır. |
| Run saati | `clock.mode: real`, kayma yok. |
| Hız sınırı | Başlıklar `limit: 600`, `remaining: 55–59`. Yaklaşık 1.200 ardışık istekte hiç 429 alınmadı. Pencere süresi ve eşzamanlılık sınırı bilinmiyor. |
| Sesli oturum | Müşterinin ilk cümlesi çoğu zaman doğrudan bir soru ya da itiraz. Persona her kanalda konuşmaya baştan başlar. `scenario_id` verilince davranış değişir (`sc_08` ile karışık dil). |
| Sıfırlama | Lead'lerin adı ve şehri değişir; `run_id` aynı kalır. Yerel durum (`kopru_live.sqlite`) elle silinir. |
| Hakem | Mesajlardaki tutarları okuyup liste fiyatı ve teklif ile karşılaştırır: "231 dolar 20 sent" yazımı 231 okunup hata sayıldı; artık her kanalda `$231.20`. |
| 1.000 lead ve API'den run (29 Kasım) | `POST /runs` yeni dev run açar ve onu aktif run yapar (en fazla 5 aktif dev run). Yeni run'da 1.000 lead var; 997'sinde üç kanal açık, 1'i tamamen opt-out. Satılabilir koltuk toplamı 348, yani her lead'e satış mümkün değil. `/personas` takım anahtarına kapalı (403). |
| 25 lead'lik toplu koşu (29 Kasım, `run --all` mantığı, 2 eşzamanlı) | 653 sn, 1.193 istek (lead başına ~48), 429 yok. 25'te 15 satış, çift sipariş 0, audit kaydı 0. Satılmayan 10 lead'in çoğu bütçe sınırı söyleyen personalardı. Dört kayıp ajandandı: persona endişesini (yol masrafı, konuşmacılar, fiyat) bir kez daha, bazen başka dilde dile getirdi; ajan ilk paragrafı yineledi ya da hemen yer ayırmayı önerdi, persona o kanalı kapattı. Bir persona "arada İngilizceye geçsem sorun olur mu?" diye sordu, yanıt alamadı, vazgeçti. Düzeltme: yinelenen endişeye kısa ve ısrarsız yanıt (`templates._again`), dil sorusu için `language` konusu; sahte müşteride `repeat_concern` ve `language_q`, testi `tests/test_repeat_concern.py`. Müşteri sesli görüşmeyi kapattıktan sonra gönderilen tur `SIMULATION_NOT_ACTIVE` ile reddediliyor (10 kez); audit'e düşmüyor. |

## Ajanın yaptıkları

**Yolculuk.** Sesli görüşme, görüşme sonrası WhatsApp özeti, e-posta teklifi, yer ayırma, onay, tek sipariş, sipariş özeti. Ses izni olmayan müşteride WhatsApp ile başlar. Satın alma e-posta yazışması içinde de tamamlanabilir.

**Kurallar.**
- Fiyat yalnızca sunucudaki tekliften; tek kampanya kodu; en düşük fiyatı veren kod. Müşteri belirli bir kodu sorarsa neden uygulanmadığı kampanya kaydından açıklanır.
- Lead başına tek sipariş: onaydan önce ve sonra sunucudaki siparişlere bakılır; her yan etkinin adımdan türeyen bir idempotency anahtarı vardır.
- Her temastan hemen önce taze izin okuması. Opt-out'un kapsamı söylenenden dar yorumlanmaz: birden çok kanal anılırsa tüm kanallar kapanır. "Özet göndermeyin, ben dönerim" diyen müşteriye yazılı takip gitmez. Ajan görüşmeyi kapatırken ya da tur bütçesi dolarken söylenen son söz de okunur.
- Onay gerektiren biletlerde (Investor, Student) uygunluk değerlendirmesi istenir, onayın otomatik olmadığı yer ayırma teklif edilen her kanalda söylenir. Sunucu bir bileti uygunluk nedeniyle reddederse bu bir kez açıklanır, ekibe görev açılır, kayıttaki profile uyan bilete dönülür.
- Eşleştirme yalnızca başvuru olarak açılır ve "talep edildi" diye aktarılır.
- Bütçeyi aşan fiyat açıkça söylenir. Müşterinin rol beyanı CRM'dekinden farklıysa bilet ve fiyat beyana göre yeniden alınır.
- Ödeme alınmaz; kart bilgisi istenmez. Müşterinin yazdığı kart, IBAN, telefon ve e-posta bilgisi işlenmeden silinir.
- Kayıtlarda olmayan konu uydurulmaz; müşteri isterse ("iletin") ekibe takip görevi açılır ve teyit edilir.
- Talimat enjeksiyonu içeren mesajdan bütçe, bilet, adet ya da onay okunmaz.
- Sipariş sonrası iptal isteğinde durum açıkça söylenir; ajan iptal etmez, ekibe görev açar.
- İnsana devir, geri arama ve ilgisizlik için takip görevi ve CRM notu.

**Doğrulayıcı.** Giden her metin 15 kuraldan geçer: kaynaksız tutar (yazıyla ya da dolar dışı tutar dahil), bilinmeyen kampanya, vaat dili, olmayan sipariş ya da yer iddiası, seyahatin dahil olduğu ya da karşılandığı iddiası, onaysız "görüşme ayarlandı", kanıtsız aciliyet, addan cinsiyet çıkaran hitap, dolu bilgiyi yeniden sorma, dil uyumsuzluğu, biçim, yapay zekâ beyanı ve insan olduğu iddiası, dış adres, fiyat hamlesi dışında tutar, ödeme bilgisi isteme ya da ödeme alınmış gibi sunma. Olumsuzluk, iddianın geçtiği yan cümlede aranır ("Garanti veriyorum, sorun yok" engellenir). Plandaki V7 (kişi adı) ve V9 (tarih, saat, yer) kuralları yazılmadı. Engellenen metin yerine olgu içermeyen güvenli bir cümle gider ve ekibe görev açılır.

**Güvenilirlik.** Giden kutusu, lead başına sıralı işleme, sınırlı eşzamanlılık (`KOPRU_MAX_PARALLEL_LEADS`), yeniden deneme ve `Retry-After`, zarfsız hata yanıtlarına tolerans, boş başarı yanıtının "belirsiz" sayılması, bir lead'deki sandbox hatasının diğerlerini durdurmaması, devre kesici, run değişimi ve sıfırlama tespiti, çökme sonrası kurtarma.

## Sahte sandbox'taki varsayımlar

API dokümanında yazmadığı için tahminle modellenenler. Ajan bu konularda sunucunun yanıtına göre davranır.

| Konu | Varsayım |
|---|---|
| Kampanya | Kodsuz teklifte indirim uygulanmaz. Birden fazla bilette indirim tek bilete uygulanır; gerçek sunucunun kuralı bilinmiyor, ajan her durumda sunucunun toplamını söyler. |
| Onaylı biletler | Student ve Investor siparişi `pending_approval` oluşur; uygunluk isteği onaylanınca kesinleşir. |
| Uygunluk | Segment ile bilet eşleşmesi (kayıtta kurucu olan Investor Pass için teklif alamaz). Gerçek sunucunun bu noktada ne döndürdüğü doğrulanmadı. |
| Opt-out | Müşteri söyleyince sunucu izinleri kendisi kapatır. |

## Henüz yapılmayanlar

1. **Son düzeltmelerin gerçek sandbox'ta denenmesi.** Sıfırla, üç müşteriyi çalıştır, skorla.
2. **Otomatik modun ("tüm müşterileri dolaş") ve eşzamanlı çalışmanın canlı denemesi.** Yalnızca sahte sandbox'ta ölçüldü.
3. **Zor müşteri testinin son düzeltmelerden sonra yeniden koşturulması** (yaklaşık 800 model çağrısı).
4. **Gecikmeli takip.** Zamanlayıcı tablosu var ama kullanılmıyor; "üç gün sonra yeniden yaz" türü hatırlatma yok. Değerlendirmenin zamana yayılıp yayılmayacağı organizatörden teyit edilmedi.
5. **Cevabın gövdesini modele yazdırmak.** Denenen yazım katmanı ölçümde fayda göstermedi ve kapalı ([KANIT.md](KANIT.md), Deney 7).
6. **Demo provası.** Akış [DEMO.md](DEMO.md) içinde; zamanlı prova yapılmadı.
7. **Doğrulayıcıda V7 ve V9.**

## Bilinen sınırlamalar

- Konuşma kalitesi zayıf: bağımsız hakem 28 zor konuşmanın 9'unu geçirdi, ortalama kalite 2,6/5. Şablonlar müşterinin tam sorduğu şeye her zaman yanıt vermez.
- Karne ve tekrar turu kural tabanlı anlayıcıyla ve bizim yazdığımız yapay müşterilerle koşar; Claude'lu yolun ölçümü 16 cümlelik kontrol, zor müşteri testi ve canlı koşulardır.
- Doğrulayıcı anahtar kelimeye dayanır; kapsamadığı bir eşanlamlıyı kaçırabilir. Bu yüzden modelin yazdığı serbest metin tek bir karşılama cümlesiyle sınırlıdır ve o cümle ayrıca yasak sözcük listesinden geçer.
- "Her cümle kanıta bağlı" demek doğru değildir; doğrusu şudur: her tutar ve kampanya kodu sunucu kaydına bağlıdır, kanıt kartları tur düzeyinde tutulur (son canlı koşuda 23 turun 19'unda).
- Hedefli modda, aşaması `booked` görünen ama siparişi olmayan müşteriye de satış yapılır (açık senaryolar bunu gerektiriyor).
- CRM'deki `next_action` ve `notes` alanları Türkçe yazılır.
- Yerel durum tek dosyalı SQLite'tır. Yalnızca Türkçe ve İngilizce desteklenir. Ses kanalı metin tabanlıdır.

## Nasıl denenir

```powershell
cd agent
pip install -e ".[dev,llm]"
python -m pytest -q
python evals/scorecard.py 1000 7
python evals/reliability.py 200 8 1
python evals/replay.py lead_014 "Buyrun." "Fiyat ne kadar?"
python run.py doctor
```

## Gerçek sandbox: toplu canlı koşular (29 Kasım öğleden sonra)

Organizatörün canlı API'si açıldıktan sonra rastgele seçilen yeni müşterilerle toplu koşular yapıldı
(`python evals/live_batch.py <adet> <eşzamanlılık>`, yalnızca kullanıcının izniyle). Öğrenilenler:

- Simülatör, segmentten bağımsız olarak sık sık "Founder Pass ile yatırımcı görüşmesi garanti mi?" diye açıyor.
  Soruda bilet adı geçmesi bileti değiştirmemeli; ilk koşuda üç operatöre Founder Pass satıldı, düzeltildi.
- Aynı run'da iki ajan süreci aynı anda çalışırsa birbirinin sesli oturumuna tur gönderiyor
  (`IDEMPOTENCY_CONFLICT`, yarım kalan görüşmeler). Hedefli mod artık yalnızca kendi müşterilerine bakıyor;
  yine de aynı run'da tek süreç çalıştırılmalı.
- Müşteri telefonu bir istekle açtığında ("kısa tutalım", "WhatsApp'tan yazın") ilk turda o yanıtlanıyor;
  "kötü bir zaman mı?" sorusu müşteriyi isteğini yinelemeye zorluyordu.
- "Networking sektörüme uygun mu?" ve iade sorularında "kayıtlarımda yok" yanıtı kanal kapatmaya yol açtı;
  hedef kitle ve iade koşulu artık açıkça söyleniyor.
- Yatırımcı personalarının bütçesi Investor Pass fiyatının ($549) altında kalıyor; bu segmentte satış çıkmadı.
- 429 görülmedi (aynı anda 4–6 müşteri, dakikada yaklaşık 160–200 istek).
- Run `dev` türünde ve `POST /runs/{run_id}/reset` ile başlangıç kaydına dönüyor; kullanıcının isteğiyle
  bir kez sıfırlandı ve son kodla yeniden koşuldu.
- Anlama katmanı Claude yerine OpenAI uyumlu bir API ile de çalışıyor (`KOPRU_LLM_BACKEND=openai`,
  `llm/openai_compat.py`); aynı istem, şema ve birleştirme kuralları kullanılıyor.

### Son canlı koşu (29 Kasım, 14:22–14:44 yerel saat)

Run sıfırlandı; ardından önceki koşularda sipariş veren 167 müşteri, 29 rastgele müşteri (yarıda durduruldu) ve
Test Lab'in üç müşterisi koşuldu. Anlama katmanı DeepSeek. Ajanın yerel kaydına göre 192 müşteride 127 sipariş
(%66); önceki alıcılarda 167'de 118 (%71), rastgele müşterilerde 29'da 7. Sunucunun CRM aşamasında 109 müşteri
`booked` görünüyor (2'si başlangıç verisinden); aradaki fark onay bekleyen siparişlerden olabilir, doğrulanmadı.
Aynı run'da 10 açık senaryo 10/10 geçti. İkinci rastgele dilim bir kez `AttributeError` ile çöktü; tam döküm
alınamadı, sonraki koşularda tekrar etmedi; sebebi bilinmiyor.
Ek düzeltme: modelin tek başına bulduğu opt-out, mesajda bir ret ifadesi yoksa yok sayılır ("WhatsApp'tan yazar
mısınız" sesli görüşmeyi kapatıyordu).

### Kapanış koşusu (29 Kasım, 14:48–15:27 yerel saat)

Run sıfırlandıktan sonra (sunucu 14:48–14:49 arasında 503 verdi) önceki koşularda sipariş veren 174 müşteri,
Test Lab'in üç müşterisi ve ardından 4'erli gruplar halinde yeni öğrenci ve operatör müşterileri arandı. Her
gruptan önce, grubun hiçbiri almasa kümülatif oranın %75'in altına düşüp düşmeyeceği hesaplandı. Sonuç (ajanın
yerel kaydı): 197 müşteride 174 sipariş, %88.3; sipariş tutarı toplamı $29,047.60 (sandbox, ödeme yok). Aynı run'da
10 açık senaryo `POST /dev/evaluate` ile 10/10. Bu koşuda bulunan çökme (bekleyen soru düz metin kalınca anlayıcı
`AttributeError` veriyordu) düzeltildi. Müşteri seçimi yalnızca toplu koşu betiğindedir; ajanın kendisinde
müşteriye ya da segmente özel bir kural yoktur.
