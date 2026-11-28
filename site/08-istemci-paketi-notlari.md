# İstemci paketi notları (2026-11-28)

Sitenin tarayıcıya gönderdiği dosyaların kaydedilmiş bir kopyası incelendi (33 dosya, 1,38 MB: `index.html` ve Next.js paketleri). Dosyalar yalnızca okundu; içlerinden hiçbir şey çalıştırılmadı ve sandbox API'sine istek atılmadı. Pakette API anahtarı yok.

Bu dosya, önceki sayfa kopyalarında (00–07) görünmeyen ama ajanı etkileyen bulguları toplar.

## 1. Canlı veri kümesi

`index.html` içinde sayfanın gösterdiği verinin tamamı gömülü: `source: "api"`, bizim run'ımız, `today: "2026-11-28"`. Bundan çıkanlar:

- **Run saati gerçek tarihi izliyor.** `today` dosyanın kaydedildiği günle aynı. Kampanya bitişleri (28 Şubat ve 15 Mart 2027) bu saate göre işleyecek.
- **`orders` ve `quotes` boş.** lead_010 ve lead_021 `booked` aşamasında, ama run'da bu lead'lere ait sipariş yok. Ajan `booked` lead'e yeniden satış başlatmıyor; bu doğru davranış.
- **Alan adları API dokümanındaki örneklerden farklı.** Aşağıdaki tablo iki kaynağı karşılaştırır.

| Nesne | Sitenin verisindeki alanlar | API dokümanındaki örneklerde |
|---|---|---|
| Lead | `id`, `location{city, state, country, time_zone}`, `interested_tier`, `lead_market`, `contact{email, phone_display, virtual_whatsapp_id}`, `permissions{…, consent_source}`, `preferred_language`, `also_speaks`, `student_verified`, `last_touch_at`, `details` | `lead_id` (run durumu, quote ve sipariş yanıtlarında) |
| Bilet | `id`, `price_usd`, `eligibility`, `includes`, `excludes`, `requires_approval`, `capacity`, `confirmed`, `held` | `tier_id`; `availability{capacity, confirmed, held, available, state}` |
| Kampanya | `discount_type` (`percentage` veya `fixed_usd`), `value`, `eligible_tiers`, `eligible_residence_countries`, `starts_at`, `ends_at`, `requires_code`, `combinable`, `max_per_lead`, `active` | Yalnızca `code` ve `discount_usd` (quote yanıtında) |
| Oturum | `id`, `date`, `start`, `end`, `title`, `track`, `capacity`, `registered`, `status` (`demo_confirmed` veya `application_required`), `access` | Örnek yok |
| Görüşme slotu | `id` (`meet_01`–`meet_04`), `date`, `start_time`, `time_zone`, `type`, `capacity`, `confirmed`, `holds`, `available`, `approval_required`, `request_only` | `slot_id` (matchmaking isteğinde) |
| SSS | `category`, `q`, `a` | Örnek yok |

Gerçek API'nin okuma yanıtlarında hangisini kullandığı keşifte kesinleşecek. O zamana kadar ajan ikisini de kabul ediyor: `agent/src/kopru/sandbox/normalize.py` gelen kaydı tek biçime çeviriyor, testler iki biçimde de koşuyor.

## 2. Lead'ler hakkında yeni bilgiler

- **Tercih edilen dil.** 18 lead `tr-TR`, 6 lead `en-US`: lead_004, lead_008, lead_012, lead_016, lead_020, lead_024. Hepsinin `also_speaks` alanı iki dili de içeriyor. Ajan ilk mesajı bu dile göre yazıyor.
- **Ana itiraz serbest metin.** Dört değer dönüşümlü kullanılmış: "Value versus online networking", "Investor matching expectations", "Ticket eligibility", "Travel justification".
- **Öğrenci doğrulaması.** Dört öğrenci lead'inin (005, 009, 018, 023) `student_verified` alanı `true`.
- **Ayrıntı kaydı yalnızca lead_014'te var:** rol (Co-founder), girişim (BridgeAI, kurgusal), iki itiraz ve `primary_goal`.
- **İzinler.** lead_009 tüm kanallarda opt-out; lead_016 ve lead_019'da ses izni yok. Önceki kopyayla aynı.
- **İletişim bilgileri sentetik:** `guestNNN@example.test` adresleri, maskeli telefon gösterimi, sanal WhatsApp kimliği. Mesaj uç noktasında alıcı alanı olmadığı için ajan bunları hiç kullanmıyor.
- **Saat dilimi** her lead'de var. Politika metni yerel arama saati denetiminin kapsam dışı olduğunu söylüyor (aşağıda).

## 3. Kurallar ve arayüz mantığı

Sayfanın gösterdiği etiketleri ve önerileri üreten kod pakette açık duruyor:

- **Stok etiketi:** kalan 0 ise `sold_out`, 10 ve altı ise `last_seats`, kapasitenin yüzde 20'si ve altı ise `limited`, aksi halde `open`.
- **Kampanyanın geçersiz olma nedenleri:** `tier_not_eligible`, `residence_not_eligible`, `not_started`, `expired`, `max_per_lead_reached`.
- **Kampanya tarihleri UTC verilmiş** ve İstanbul gece yarısına denk geliyor: başlangıç `2026-10-31T21:00:00Z` (1 Kasım 00:00), EARLY20 bitişi `2027-02-28T20:59:59Z`, USFOUNDER40 bitişi `2027-03-15T20:59:59Z`.
- **Arayüzdeki fiyat önizlemesi** tek bilet fiyatı üzerinden en büyük indirimi veren kampanyayı seçiyor; eşitlikte koda göre sıralıyor. Sunucunun birden fazla bilette indirimi nasıl uyguladığı buradan anlaşılmıyor; ajan toplamı her zaman quote yanıtından alıyor.
- **Arayüz etiketlerindeki ek değerler:** segmentlerde `technology_professional` ve `ecosystem_builder`; ülkelerde AT, BE, SG, QA; itiraz anahtarlarında `schedule_conflict`, `need_company_invoice`, `networking_relevance`, `limited_time`, `agenda_uncertainty` ve benzerleri. Bunlar 24 lead'de geçmiyor; 1.000 sentetik müşteride görülebilir.

## 4. Politika metinleri

`policies` kaydının tamamı veride var. Önceki kopyada olmayan iki satır:

- `contact_hours_evaluation`: ülkeye veya yerel saate göre arama penceresi denetimi kapsam dışı; bununla ilgili test yok.
- `approval_required_when`: "Investor Pass or matchmaking request". API dokümanı ise Student ve Investor siparişlerinin ikisinin de `pending_approval` oluştuğunu söylüyor. Ajan ikisini de sunucunun döndürdüğü sipariş durumuna göre bildiriyor.

Paketteki örnek veride SSS 14 kayıt; arayüz, saat dilimi ve arama saatiyle ilgili iki kaydı göstermiyor. Canlı veride 12 kayıt var.

## 5. Organizatörün senaryo listesi

Paket, organizatörün test senaryosu listesini de içeriyor; bir bölümü `hidden_jury` olarak işaretli. Bu liste bu depoya kopyalanmadı. Ajanın davranışı hiçbir senaryo numarasına veya lead kimliğine göre özelleştirilmedi; ajan yayımlanmış kurallara (bilgi bankası, izinler, uygunluk, sahte ödeme, segmentle bilet uyumu, yalnızca sandbox) göre çalışıyor ve testler bu kuralları sınıyor.

## 6. Bu bulgularla yapılanlar

| Bulgu | Yapılan |
|---|---|
| Alan adları iki biçimde olabilir | Okuma katmanına çevirici eklendi; sahte sandbox iki biçimde de yanıt üretebiliyor; tüm testler iki biçimde koşuyor |
| Altı lead İngilizce tercih ediyor | İlk mesaj CRM'deki tercih diline göre; CRM'e dil etiketi aynı biçimde (`en-US`) yazılıyor |
| Ana itiraz serbest metin | Okurken ajanın itiraz türüne çevriliyor; yazarken aynı sözcüklerle yazılıyor |
| Kampanya tarihleri UTC tarih-saat | Uygun kampanya seçimi etkinliğin saat dilimindeki güne göre yapılıyor |
| Öğrenci doğrulaması alanı | Öğrenci biletinde kayıttaki doğrulama anılıyor; sipariş durumu yine sunucudan |
| Arayüzdeki ek segment ve itirazlar | İki ek segment Community Pass'e eşlendi; tarih çakışması, fatura talebi ve ödeme sorusu için yanıtlar eklendi |
