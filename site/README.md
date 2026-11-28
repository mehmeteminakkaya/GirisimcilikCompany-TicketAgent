# hackathon.girisimciler.co — sitenin kopyası (2026-11-28)

Built-in browser ile tüm sayfalar ve sekmeler okundu. Yalnızca menü linkleri, sekmeler, SSS akordeonları ve lead/oturum detay pencereleri açıldı.
Tıklanmayan işlem butonları: **Anahtar oluştur**, **Sıfırla…**, **Skorla**, **Tüm açık senaryoları skorla**, **Demo turu**, **Çıkış**, **Yeniden dene**.

| Dosya | İçerik |
|---|---|
| [00-genel-bakis.md](00-genel-bakis.md) | Ana sayfa: mimari, pazar dağılımı, sandbox özeti, envanter |
| [01-challenge.md](01-challenge.md) | Core challenge, 4 track, jüri akışı, puanlama tablosu, teslimler |
| [02-etkinlik.md](02-etkinlik.md) | Bilgi bankası: biletler, quote matrisi, kampanyalar, program, politikalar, 12 SSS |
| [03-crm.md](03-crm.md) | 24 lead'in tüm alanları + sitenin örnek agent önerileri |
| [04-takvim-envanter.md](04-takvim-envanter.md) | Envanter, 7 oturumun erişim matrisi, görüşme slotları |
| [05-iletisim-ve-testlab.md](05-iletisim-ve-testlab.md) | İletişim merkezi + 10 açık test senaryosu |
| [06-developer-workspace.md](06-developer-workspace.md) | API base URL, team_id/run_id, örnek istekler, hata kodları, olay tipleri |
| [07-api-docs.md](07-api-docs.md) | Tam API sözleşmesi (openapi.json'dan üretildi) |
| [08-istemci-paketi-notlari.md](08-istemci-paketi-notlari.md) | Sitenin tarayıcıya gönderdiği veriden çıkan bulgular: canlı verinin alan adları, lead'lerin tercih dili, kampanya tarihleri, stok ve kampanya kuralları |
| [openapi.json](openapi.json) | Ham OpenAPI 3.1 spec |

## Agent için kritik bulgular (PDF'te olmayanlar)
1. **Sipariş akışı:** `POST /quotes` → `POST /ticket-holds` (15 dk) → müşteri onayı → `POST /orders/confirm {quote_id, hold_id, approval_id?}`. Müşteri onayı yoksa 422 `GUEST_CONFIRMATION_MISSING`. Dev run'da onayı `POST /dev/customer-approval` ile kaydedebiliyoruz, ancak rapor bunu `approval_source: dev_helper` olarak işaretliyor. Gizli run'da bu endpoint 404 döner; onayın gerçek konuşmadan gelmesi gerekiyor.
2. **Student ve Investor siparişleri** `pending_approval` durumunda oluşur. Bunlar için önce `POST /eligibility-requests` açılmalı; simüle organizatör birkaç saniye sonra `eligibility.approved` veya `eligibility.rejected` olayı üretir.
3. **Matchmaking** için `POST /matchmaking-requests` var ama sonuç her zaman "requested" olarak kalır, onaylanmış bir görüşme olarak sunulamaz. Bir eşleşmeyi organizatör kararı olmadan onaylayan bir endpoint yok.
4. **Fiyat:** ABD'li bir kurucu için EARLY20 ($231.20) ile USFOUNDER40 ($249) birleştirilemez ve düşük olan uygulanır. Quote yanıtında `eligible_campaigns` alanı geliyor. EARLY20 28 Şubat 2027'de, USFOUNDER40 15 Mart 2027'de bitiyor ve run'ın kendi saati (`/runs/current` clock) geçerli. `business_version` değişirse `QUOTE_STALE` hatası gelir; bu durumda yeniden quote alınır.
5. **Ses oturumu:** `simulations/start` → `/turns` döngüsü → `/end {disposition}`. Kurallar: lead başına tek aktif oturum, 60 saniye sessizlikte zaman aşımı, en fazla 40 tur veya 10 dakika. Ses izni olmayanlar lead_016 ve lead_019; bunlarla WhatsApp'tan başlanmalı.
6. **Hata enjeksiyonu (`POST /dev/faults`):** Kayıp confirm yanıtı, dolu hold, mesaj teslim hatası, olayların tekrar gelmesi, sırasının bozulması veya gecikmesi ve webhook hatası denenebiliyor. Gizli senaryoları bununla provalarız.
7. **Durum görüntüsü ve log:** `/runs/{id}/state` bir aksiyonun öncesi ve sonrası için snapshot verir. `/runs/{id}/audit` engellenen temas denemelerini gösterir. Engellenen mesaj denemeleri de `no_contact` puanında sayılıyor, yani opt-out olan lead'e mesaj göndermeyi denememek gerekiyor.
8. **Olaylar:** "at-least-once" teslim edilir, sıra garanti değildir ve `event_id` ile tekilleştirme gerekir. Polling yanıtı `poll_after_ms` döndürüyor. Webhook imzası `HMAC_SHA256(secret, "<ts>.<body>")`; 5 dakikadan eski timestamp reddedilmeli.
9. **Rate limit:** `429 RATE_LIMITED` ve `TEAM_BUSY` hatalarında `Retry-After` kullanılmalı. 503 `TEMPORARILY_OVERLOADED` aynı Idempotency-Key ile tekrar denenir. `PATCH /leads` için If-Match/ETag zorunlu değil; eski sürümle gelirse 412 döner. `deal_stage` yalnızca ileri gider; `booked` değerine yalnızca sunucu geçirir.
10. **Gizli senaryolar:** Açık senaryo numaralarında sc_09–12 ve sc_15–16 boşluk var; 6 gizli senaryo büyük ihtimalle bunlar. "Hiçbir şey yapmayan agent" yalnızca kısıtlama senaryolarını geçiyor.
11. **Takım kimlikleri:** takım MDCB, team_id `6397d164-…`, run_id `0afb0820-…`. Agent anahtarı henüz oluşturulmadı (0/5).
12. **Alan adları ve dil:** Sitenin canlı verisinde lead ve bilet kimlikleri `id` alanında, SSS `q`/`a` alanlarında, kampanya tarihleri UTC tarih-saat olarak duruyor; API dokümanındaki örnekler ise `lead_id` ve `tier_id` kullanıyor. Altı lead (004, 008, 012, 016, 020, 024) İngilizce tercih ediyor. Ayrıntılar [08-istemci-paketi-notlari.md](08-istemci-paketi-notlari.md) dosyasında.
