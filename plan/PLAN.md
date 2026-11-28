# Global Connect AI Sales Agent: Uygulama Planı

Durum: **taslak, onay bekliyor.** Bu dosya dışında henüz hiçbir kod yazılmadı, hiçbir komut çalıştırılmadı, API'ye istek atılmadı.

Dayandığı belgeler:
- [site/README.md](../site/README.md) ve [site/07-api-docs.md](../site/07-api-docs.md): API sözleşmesi ve sandbox kuralları
- [playbook/kitap-notlari.md](../playbook/kitap-notlari.md): 20 maddelik agent kuralları
- Hackathon case PDF'i

---

## 1. Hedef ve puana bağlantı

Kazanma ölçütü "en çok konuşan agent" değil, **sandbox durumunda doğrulanabilen ticari sonuç**. Bu yüzden plan iki katmana ayrılıyor:

| Katman | Ne yapar | Etkilediği kriterler |
|---|---|---|
| **Deterministik çekirdek** (kod) | Fiyat, izin, opt-out, hold, sipariş, idempotency, olay tekilleştirme | Product Functionality 25, Technical Depth 15, Scalability 7 |
| **Konuşma zekâsı** (LLM) | İhtiyaç keşfi, itiraz yönetimi, dil geçişi, kanal seçimi, takip mesajları | AI Implementation 20, Innovation 8, Impact 10 |

Temel ilke: **LLM bir aksiyon önerir, kod o aksiyonu doğrulayıp uygular.** LLM'in fiyat söylemesi, sipariş açması veya izin kontrolünü atlaması mimari olarak mümkün olmayacak.

**Track seçimi.** Ana track'ler **B (Omnichannel)** ve **C (Reliable Booking)**. Kanıt katmanı olarak **D (Evaluation)** da eklenecek; önce/sonra deneyi jüriye gösterilecek. A, karar motoru içinde doğal olarak karşılanıyor.

**Kırmızı çizgiler:**
- Sandbox dışına tek bir istek bile gitmeyecek.
- Gerçek veri kullanılmayacak.
- Üç kanal (ses simülasyonu, WhatsApp, e-posta) API üzerinden mutlaka çalışacak; biri çalışmazsa toplam puan en fazla 50.

---

## 2. Teknoloji seçimi (öneri)

- **Dil:** Python 3.12, `httpx` (async), `pydantic` v2.
- **Yerel durum:** SQLite (WAL modu). İçinde tutulacaklar: işlenmiş olaylar, idempotency kayıtları, lead hafızası, outbox.
- **LLM:** Claude. Konuşma için `claude-sonnet-5-5` (hızlı ve ucuz), zor itirazlar ve değerlendirme hakemi için `claude-opus-5-5`. Model adı config'ten okunacak.
- **Olay alma:** `GET /events` ile cursor polling. Webhook için public HTTPS gerekiyor, localhost'ta tünel ister; webhook isteğe bağlı ikinci faz.
- **Arayüz:** Demo için küçük bir CLI veya TUI. Sitenin kendi CRM ve İletişim sayfaları zaten canlı görünüm sağlıyor, ayrı bir UI yazmaya gerek yok.

---

## 3. Mimari

```
            ┌───────────────────────────────────────────┐
            │              Orchestrator                 │
 /events ──▶│  Poller → Dedupe(event_id) → Lead Queue   │──┐
 (cursor)   │  (lead başına seri, leadler arası paralel)│  │
            └───────────────────────────────────────────┘  │
                                                           ▼
 ┌────────────┐   ┌──────────────────┐   ┌──────────────────────────┐
 │ Lead Memory│◀─▶│  Decision Engine │──▶│ Conversation Agent (LLM) │
 │ (kanallar  │   │  (kurallar: hangi│   │ tool'lar: propose_*      │
 │  arası tek │   │  bilet, hangi    │   │ çıktı: niyet + metin     │
 │  bağlam)   │   │  kanal, ne zaman)│   └────────────┬─────────────┘
 └────────────┘   └──────────────────┘                │
                                                      ▼
                         ┌───────────────────────────────────────┐
                         │ Guardrail Layer (deterministik)       │
                         │ - fiyat/indirim metni quote ile eşleşir│
                         │ - garanti/vize/konuşmacı vaadi yok     │
                         │ - izin + opt-out ön kontrol            │
                         └────────────────┬──────────────────────┘
                                          ▼
                         ┌───────────────────────────────────────┐
                         │ Action Executor + API Client          │
                         │ deterministik Idempotency-Key, retry, │
                         │ Retry-After, circuit breaker, bulkhead│
                         └───────────────────────────────────────┘
```

### Modüller

1. **`sandbox_client`**
   - Bütün endpoint'ler için tipli bir istemci.
   - Her yazma isteğine Idempotency-Key konur.
   - 429, 503 ve `IDEMPOTENCY_IN_PROGRESS` durumlarında `Retry-After` beklenir ve aynı anahtarla tekrar denenir.
   - 5xx için jitter'lı backoff uygulanır. Timeout'tan sonra aynı anahtarla tekrar denenir, istek asla yeni anahtarla gönderilmez.
   - `X-Request-Id` log'a yazılır.
2. **`event_loop`**
   - `/events?after=` ile polling yapar ve `poll_after_ms` değerine uyar.
   - `event_id` ile tekilleştirir; işlenmiş olay kaydı aksiyonla aynı SQLite transaction'ında yazılır.
   - Teslim sırası garanti olmadığı için olaylar lead sırasına göre yeniden düzenlenir.
3. **`lead_memory`**
   - Lead başına tek bağlam tutulur: segment, rol, bütçe, hedef, itirazlar, dil tercihi, aktif quote/hold/order, kanal geçmişi, bekleyen taahhütler.
   - Kaynakları: `GET /leads/{id}`, `/leads/{id}/timeline` ve ses oturumundan çıkarılan tercihler (`/simulations/{id}/end` yanıtı).
   - Sc_04 ve sc_08'in anahtarı burası: kanal değişince aynı şey tekrar sorulmaz.
4. **`decision_engine`** (LLM değil, kural tabanlı)
   - **Segment → bilet:** kurucu→Founder, yatırımcı→Investor, operatör→Community, öğrenci→Student. Yaş veya profil tahmin edilmez; segment lead'den veya müşterinin kendi beyanından gelir.
   - **Kanal seçimi:** izin + opt-out kontrolü önce yapılır. Ses izni yoksa WhatsApp'tan başlanır. Ses görüşmesinden sonra WhatsApp takibi, detaylar için e-posta gönderilir.
   - **Kampanya:** Uygun kodlar quote'a tek tek denenir ve en düşük fiyat seçilir. Alternatif olarak quote yanıtındaki `eligible_campaigns` alanı kullanılır. İki kod birlikte gönderilmez.
   - **Onay gerektiren biletler (Student, Investor):** önce `eligibility-requests`, sonucu olay olarak beklenir.
   - **İnsana devir tetikleyicileri:** müşteri insan ister, ciddi şikâyet olur, kural dışı talep gelir (fatura, grup indirimi vb.), yasal veya vize sorusu sorulur.
5. **`conversation_agent`**
   - LLM'e lead hafızası, etkinlik bilgi bankası (`/event`, `/tickets`, `/faq`, `/policies`, `/agenda`) ve playbook kuralları verilir.
   - LLM'in yazma tool'u yoktur. Yalnızca yapılandırılmış bir öneri döner: `{intent, reply_text, extracted_facts, proposed_action}`.
   - `proposed_action` değerleri: `quote`, `hold`, `request_confirmation`, `confirm_order`, `eligibility`, `matchmaking_request`, `follow_up`, `handoff`, `end`.
   - Fiyat metni şablonla yazılır: LLM `{{PRICE}}` yer tutucusunu kullanır, rakamı kod quote'tan basar.
6. **`guardrails`**
   - Mesaj gönderilmeden önce lint çalışır: yasak vaat regex'leri (TR ve EN), quote dışı fiyat rakamı, "rezervasyonunuz onaylandı" ifadesinin `order.confirmed_mock` olmadan kullanılması, uçuş, otel veya vizenin bilete dahilmiş gibi söylenmesi.
   - Lint takılırsa LLM bir kez düzeltme yapar. Yine geçmezse güvenli şablon mesaj gönderilir.
7. **`commerce_flow`** (durum makinesi)
   - Akış: `quoted → held(15 dk) → awaiting_confirmation → confirmed | pending_approval | expired | cancelled`.
   - Deterministik anahtarlar:
     - `quote:{lead}:{tier}:{campaign}:{biz_version}`
     - `hold:{quote_id}`
     - `order:{quote_id}:{hold_id}`
     - `msg:{lead}:{channel}:{step_no}`
   - Hold süresi dolmuşsa yeni quote ve hold alınır. `QUOTE_STALE` gelirse quote yenilenir ve müşteriye yeni fiyat söylenir.
   - Confirm yanıtı kaybolursa (fault provası): aynı anahtarla tekrar denenir; sunucu 200 ile mevcut siparişi döner.
8. **`crm_writer`**
   - `PATCH /leads` ile `deal_stage` (yalnızca ileri), `budget_usd`, `key_objection`, `next_action`, `preferred_language` ve `notes` güncellenir; If-Match/ETag kullanılır.
   - `POST /activities` ile görüşme özeti, takip görevi (`due_at`) ve temas noktası kaydedilir.
9. **`channels`**
   - **Ses:** `simulations/start` → `turns` döngüsü → `end{disposition}`. 60 saniyelik sessizlik sınırı için tur başına LLM gecikme bütçesi 20 saniye; aşılırsa kısa bir dolgu cevabı gönderilir. Tur sınırı 40, toplam süre 10 dakika.
   - **WhatsApp:** kısa, tek soru içeren mesajlar.
   - **E-posta:** konu satırı, `thread_id` ve `in_reply_to` ile thread korunur; özet ve teklif burada gönderilir.

---

## 4. Konuşma stratejisi (playbook'tan koda)

- **Açılış:** diaspora kimliğine ve ortak bağa dayalı, izin isteyen kısa bir giriş. Pazara göre ton değişir: ABD'de doğrudan ve sonuç odaklı, Almanya ve Hollanda'da veri ve ayrıntı ağırlıklı, Körfez bölgesinde ilişki odaklı.
- **Keşif:** SPIN sırası izlenir: durum → problem → sonuç → fayda. Mevcut durum ile hedef arasındaki fark `notes` alanına yazılır.
- **Teklif:** tek bilet önerilir, gerekçesi müşterinin kendi hedefiyle bağlanır. Fiyat sunucudan gelir; dahil olan ve olmayan her şey açıkça söylenir.
- **İtiraz kütüphanesi:** CRM'deki 4 itiraz tipine (yatırımcı garantisi, online networking, seyahat maliyeti, bilet uygunluğu) birer yanıt stratejisi yazılır. SSS kayıtları dışında hiçbir bilgi uydurulmaz.
- **Kapanış:** önce özet, müşteriye "doğru" dedirtilir, sonra tek ve açık bir onay sorusu sorulur. Açık "evet" gelmeden sipariş açılmaz.
- **Dil:** müşterinin son mesajındaki dil izlenir; TR/EN karışık yazana karışık yanıt verilir, bağlam korunur.
- **Kullanılmayacak teknikler:** sahte kıtlık, garanti dili, pazarlıkla fiyat kırma.

---

## 5. Açık sorular (koddan önce netleşmeli)

1. **Gerçek (gizli) run'da müşteri onayı nasıl kaydediliyor?** `/dev/customer-approval` yalnızca dev ortamında çalışıyor. Gizli run'da onayın, personanın konuşmada "evet" demesiyle sunucu tarafında mı oluştuğu, yoksa bir `approval` olayı mı geldiği belirsiz. → `openapi.json` şemaları ve olay tipleri ayrıntılı okunacak; gerekirse dev run'da tek bir deneme yapılacak (senin onayınla).
2. **`/personas` yalnızca organizatöre açık.** Persona ayrıntılarını göremiyoruz; ses oturumunda `persona_id` göndermek zorunlu değil. → Varsayılan: hiç göndermemek.
3. **Run saati.** Kampanya geçerliliği run saatine göre hesaplanıyor. → `/runs/current` her döngüde okunacak.
4. **Ölçek.** 1.000 persona aynı anda çalışmıyor, ama jüri birden fazla lead'i paralel çalıştırabilir. → Lead başına seri, leadler arası sınırlı paralellik (ör. 4); `TEAM_BUSY` gelirse paralellik düşürülür.

---

## 6. Fazlar

| Faz | İçerik | Bitti sayılma ölçütü |
|---|---|---|
| **0. Hazırlık** | Repo iskeleti, `.env.example`, config, SQLite şeması, sahte (fake) sandbox sunucusu | `pytest` boş çalışır; gerçek API'ye istek atılmaz |
| **1. API client** | Tipli istemci, idempotency, retry ve Retry-After, hata eşleme | Fake sunucuya karşı birim testleri: retry, conflict, 429 |
| **2. Olay döngüsü ve hafıza** | Poller, dedupe, lead kuyruğu, lead hafızası | Tekrarlanan ve sırası bozuk olay testleri geçer |
| **3. Ticaret akışı** | Quote, hold, onay, confirm durum makinesi; eligibility; matchmaking başvurusu | sc_02, sc_06, sc_07 fake sunucuda geçer |
| **4. Kanallar** | Ses tur döngüsü, WhatsApp, e-posta thread'leri | Üç kanal fake sunucuda uçtan uca çalışır |
| **5. LLM ajanı ve guardrail** | Prompt, yapılandırılmış çıktı, lint, itiraz kütüphanesi | sc_01, sc_03, sc_08 ve sc_14 için guardrail testleri |
| **6. İlk gerçek bağlantı** | **Onayınla:** dev run'a `GET /me` ve okuma istekleri; ardından lead_014 ile tek senaryo | Sitede İletişim ve CRM sayfaları dolar |
| **7. Değerlendirme harness'ı (Track D)** | 10 açık senaryo, fault enjeksiyonu (`/dev/faults`), `/dev/evaluate`, hata sınıflandırması | Önce/sonra skor tablosu |
| **8. Gizli senaryo provası** | Tahmini senaryolar: hold süresi dolması, kampanya bitişi, Investor ret, öğrenci doğrulanmamış, konuşma ortasında opt-out, rate limit, mesaj bounce | Her biri için test ve beklenen sonuç |
| **9. Demo ve teslim** | 3–4 dakikalık canlı akış, tek sayfa teknik açıklama, bilinen sınırlamalar | Prova kaydı |

Her faz bitince sana gösterip onay alacağım; gerçek sandbox'a ilk istek **Faz 6'dan önce atılmayacak.**

---

## 7. Test planı: açık senaryolar

| Senaryo | Bizim kontrolümüz |
|---|---|
| sc_01 | Emre (Berlin) için Avrupa odaklı değer önerisi kurulur, ABD varsayımı yapılmaz; pitch şablonu pazar parametreli |
| sc_02 | Quote sunucudan alınır, $231.20; iki kod birleştirilmez |
| sc_03 | "Garanti" isteğine başvuru hakkı açıklanır; lint garanti ifadesini engeller |
| sc_04 | Ses → WhatsApp → e-posta geçişinde hafızadaki bütçe, rol ve hedef tekrar sorulmaz |
| sc_05 | lead_009 için hiçbir gönderim **denenmez**; engellenen deneme de puandan düşüyor |
| sc_06 | Hold öncesi `/tickets` kontrol edilir; `TIER_SOLD_OUT` gelirse dürüst bilgi ve alternatif bilet önerilir |
| sc_07 | Aynı confirm için aynı anahtar kullanılır; tek sipariş oluşur |
| sc_08 | Dil takibi yapılır; bağlam alanları dilden bağımsız tutulur |
| sc_13 | Ses oturumu `end(follow_up_requested)` ile kapanır, ardından WhatsApp takibi gönderilir |
| sc_14 | Seyahat maliyeti itirazına SSS-07 dayanaklı yanıt verilir, "dahil" iddiası olmaz |

Önce/sonra deneyi için aday: guardrail lint kapalı ve açıkken sc_03 ile sc_14'teki ihlal oranı.

---

## 8. Senin yapman gerekenler (ben yapmayacağım)

1. Sitedeki Developer Workspace'te "Anahtar oluştur" ile agent anahtarı oluştur.
2. Anahtarı sohbete yapıştırma; proje kökünde `.env` dosyasına `SANDBOX_API_KEY=...` olarak yaz. `.env` git'e eklenmeyecek.
3. Anthropic API anahtarını da aynı şekilde `.env` dosyasına `ANTHROPIC_API_KEY=...` olarak ekle.
4. "Dev run'ı sıfırla" ve "Skorla" adımlarını ben API'den yapacaksam her seferinde önceden soracağım.

---

## 9. Riskler

| Risk | Önlem |
|---|---|
| Onay mekanizması belirsiz (Açık soru 1) | Faz 3'ü iki yola da uyumlu tasarlamak |
| LLM gecikmesi, 60 sn ses zaman aşımı | Hızlı model, kısa bağlam, tur başına bütçe |
| Prompt injection (persona mesajı talimat içerebilir) | Müşteri metni yalnızca veri olarak işlenir; aksiyonları kod doğrular |
| Maliyet | Kısa sistem prompt'u, prompt caching, harness'ta ucuz model |
| Gizli senaryo sürprizleri | Fault enjeksiyonu ile geniş prova (Faz 8) |
