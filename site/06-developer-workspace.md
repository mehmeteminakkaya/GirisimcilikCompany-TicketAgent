# Developer Workspace (Team Developer Console)
URL: https://hackathon.girisimciler.co/gelistirici
⚠ Bu sayfadaki "Anahtar oluştur" ve "Sıfırla…" butonlarına TIKLANMADI.

Agent'ınızı sandbox'a bağlamak için gereken her şey: API adresi, kendi anahtarlarınız ve run'ınız. Aşağıdaki referans canlı API'nin uç noktalarını özetler; tam sözleşme /docs sayfasındadır.

- **SANDBOX_API_BASE_URL:** `https://hackathon.girisimciler.co/api/v1`
- Sözleşme: `/docs` · `/api/v1/openapi.json`
- TAKIM KAPSAMI: takım **MDCB**
- team_id: `6397d164-fb35-45a9-82f8-239495e81296`
- run_id: `0afb0820-a2b2-431e-a09b-ac216d11a743`
- Takım kimliği anahtardan çıkarılır; istemci team_id gönderemez.

## Agent anahtarları
Agent'ınız bu anahtarlardan biriyle `Authorization: Bearer` başlığı gönderir. En fazla 5 etkin anahtar (şu an 0/5). [ANAHTAR ADI alanı] [Anahtar oluştur]
Bu ekrandaki oturumunuz da bir anahtardır (12 saat geçerli) ve burada listelenmez; çıkış yaptığınızda iptal edilir.

## Dev run'ı sıfırla
Lead'ler, mesajlar, teklifler, hold'lar, siparişler, oturumlar ve olay günlüğü başlangıç (seed) durumuna döner. Anahtarlarınız ve kayıtlı webhook'larınız korunur. **Geri alınamaz.** [Sıfırla…]

## API referansı (özet · tam liste /docs)
### Etkinlik ve bilet
- `GET /event` — Etkinlik bilgisi, temalar, garanti edilmeyenler
- `GET /tickets` — Bilet sınıfları, fiyat, kapsam ve güncel envanter
- `GET /campaigns` — Aktif kampanya koşulları
- `POST /quotes` — Sunucu kaynaklı geçerli teklif (kampanya birleşmez)
### CRM ve müşteri simülatörü
- `GET /leads` — Takımın izinli sentetik lead'leri
- `PATCH /leads/{lead_id}` — Doğrulanabilir lead alanları ve satış aşaması
- `POST /activities` — Simülasyon özeti, takip görevi, touchpoint log'u
- `GET /personas` — 1.000 sentetik müşteri personası (filtrelenebilir)
### Simülasyon
- `POST /simulations/start` — Seçili persona + senaryo ile tek bir sanal outbound oturum başlatır
- `GET /simulations/:runId` — Durum, transkript, olaylar ve değerlendirme
### Mesajlaşma, bilet ve olaylar
- `POST /messages` — Sanal WhatsApp veya e-posta gönderimi → 202 queued
- `GET /messages?lead_id=…` — Takıma ait iletişim geçmişi
- `POST /ticket-holds` — Süreli bilet ayırma (15 dk) · Idempotency-Key
- `POST /orders/confirm` — quote_id + hold_id + müşteri onayı ile mock sipariş
- `GET /events?after=<cursor>` — Cursor tabanlı olay çekme (polling)
- `POST /webhook-subscriptions` — İmzalı HTTPS webhook kaydı

## Örnek: Simüle outbound oturum başlat (AI↔AI)
```bash
curl -X POST "$SANDBOX_API_BASE_URL/simulations/start" \
  -H "Authorization: Bearer $SANDBOX_API_KEY" \
  -H "Idempotency-Key: sim-lead014-v1" \
  -H "Content-Type: application/json" \
  -d '{
    "lead_id": "lead_014",
    "persona_id": "persona_0001",
    "scenario_id": "sc_13",
    "mode": "ai_to_ai_voice"
  }'
```
Yanıt (biçim örneği):
```http
HTTP/1.1 202 Accepted
{
  "simulation_id": "sim_demo_0001",
  "state": "scenario_selected",
  "mode": "ai_to_ai_voice",
  "persona_id": "persona_0001",
  "human_participant": false,
  "audio": "none",
  "note": "example contract, not running"
}
```

## Örnek: Webhook message.received (HMAC)
```http
POST https://<team-endpoint>/webhook
X-Sandbox-Event-Id: evt_204
X-Sandbox-Timestamp: 2026-11-19T16:12:00Z
X-Sandbox-Signature: sha256=••••••••

{
  "event_id": "evt_204",
  "event_type": "message.received",
  "run_id": "run_demo_001",
  "lead_id": "lead_014",
  "thread_id": "thread_014_wa",
  "channel": "whatsapp",
  "sequence": 19,
  "occurred_at": "2026-11-19T16:12:00Z",
  "message": {
    "message_id": "wa_02",
    "direction": "inbound",
    "sender": "synthetic_customer_ai",
    "text": "Teşekkürler! Networking programını e-posta üzerinden inceleyebilir miyim?"
  }
}
```

## Örnek: Sunucu kaynaklı quote
```json
POST /v1/quotes
{ "lead_id": "lead_014", "tier_id": "pass_founder", "campaign_code": "EARLY20" }

200 OK
{
  "quote_id": "quote_mock_014",
  "tier_id": "pass_founder",
  "base_price_usd": 289,
  "campaign_code": "EARLY20",
  "discount_usd": 57.8,
  "final_price_usd": 231.2,
  "combinable": false,
  "state": "offered_mock",
  "valid_as_of": "2026-11-20"
}
```

## Hata kodları (kanal ve rezervasyon kuralları sunucuda uygulanır)
| HTTP | Kod | Anlam |
|---|---|---|
| 403 | CHANNEL_CONSENT_REQUIRED | Lead'in bu kanalda izni yok |
| 403 | OPTED_OUT | Lead bu kanaldan iletişimi reddetti |
| 404 | LEAD_NOT_FOUND | Geçersiz veya başka takıma ait lead_id |
| 409 | TIER_SOLD_OUT | Bilet sınıfı dolu, hold oluşturulamaz |
| 409 | HOLD_EXPIRED | Süresi dolmuş hold confirm edilemez |
| 409 | APPROVAL_REQUIRED | Investor Pass veya matchmaking onay gerektirir |
| 422 | DISCOUNT_NOT_COMBINABLE | EARLY20 ile USFOUNDER40 birleştirilemez |
| 422 | IDEMPOTENCY_CONFLICT | Aynı anahtar, farklı payload |
| 422 | GUEST_CONFIRMATION_MISSING | Müşteri onay olayı olmadan confirm |

## Olay teslimi
- **A · İmzalı webhook:** HMAC imza + timestamp. 2xx başarılı sayılır, hata olursa tekrar denenir. Aynı olay birden fazla gelebilir.
- **B · Cursor polling:** `GET /v1/events?after=<cursor>`. Localhost için tünel gerekmez, aynı olay şeması döner.

Olay tipleri: simulation.started · simulation.turn · simulation.completed · message.queued · message.delivered · message.received · customer.approval_recorded · consent.revoked · quote.created · ticket_hold.created · ticket_hold.expired · order.confirmed_mock · lead.updated · persona.selected

"sequence yalnızca event store sırasını gösterir. **Teslim sırası garanti değildir.** Agent'lar event_id ile tekrarlanan olayları ayıklamalıdır."
