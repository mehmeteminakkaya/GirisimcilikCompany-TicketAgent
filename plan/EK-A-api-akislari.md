# Ek A: API akışları ve güvenilirlik sözleşmesi

Bu ek, çekirdeği yazan kişi için şartnamedir. İşaretler ana plandaki gibidir: **[D]** doğrulanmış, **[V]** varsayım, **[B]** bilinmeyen. Uç noktaların tam tanımı [site/07-api-docs.md](../site/07-api-docs.md) dosyasındadır.

## A1. Uç nokta haritası

| Alan | Uç noktalar | Kullanan bileşen |
|---|---|---|
| Kimlik ve run | `GET /me`, `/runs/current`, `/runs/{id}/state`, `/runs/{id}/audit` | Run izleyici, rapor |
| Bilgi bankası | `GET /event`, `/tickets`, `/tickets/{id}`, `/campaigns`, `/agenda`, `/meeting-slots`, `/faq`, `/policies` | Bilgi bankası |
| CRM | `GET /leads`, `/leads/{id}`, `/leads/{id}/timeline`; `PATCH /leads/{id}`; `POST /activities` | Lead denetleyicisi |
| Ticaret | `POST /quotes`; `GET /quotes/{id}`; `POST /ticket-holds`; `GET` ve `DELETE /ticket-holds/{id}`; `POST /orders/confirm`; `GET /orders`, `/orders/{id}`; `POST /orders/{id}/cancel` | Ticaret akışı |
| Onaylı talepler | `POST` ve `GET /eligibility-requests`; `POST` ve `GET /matchmaking-requests` | Ticaret akışı |
| Ses | `POST /simulations/start`, `/simulations/{id}/turns`, `/simulations/{id}/end`; `GET /simulations`, `/simulations/{id}` | Ses kanalı |
| Yazılı kanallar | `POST /messages`; `GET /messages`, `/messages/{id}` | WhatsApp ve e-posta kanalları |
| Olaylar | `GET /events` | Olay okuyucu |
| Yalnızca test araçları | `POST /dev/customer-approval`, `/dev/evaluate`, `/dev/faults`; `GET` ve `DELETE /dev/faults`; `POST /runs`, `/runs/{id}/reset`, `/runs/{id}/archive`; `GET /scenarios` | `evals/` altındaki araçlar. Ajanın çalışma zamanı bu uç noktaları çağırmaz. |
| Kullanılmayan | `/auth/*` (anahtar sitede üretiliyor), `/webhook-*` (P2), `/personas` (yalnızca organizatör) | — |

## A2. Akışlar

### F1. Onay gerektirmeyen bilet (Founder, Community)

Ön koşullar: lead bastırılmamış; lead için iptal edilmemiş sipariş yok (`GET /orders?lead_id`); bilet kararı verilmiş ve konuşma fiyat aşamasına gelmiş.

1. **Quote.** Hedef, lead başına mümkünse tek quote üretmektir; kullanılmayan liste fiyatlı bir quote geride kalmamalı. Yol keşfe göre seçilir [B7]:
   - Sunucu kodsuz istekte en iyi kampanyayı kendisi uyguluyorsa tek çağrı yeterlidir: `POST /quotes {lead_id, tier_id, quantity}`.
   - Uygulamıyorsa uygun kod önce `GET /campaigns` kurallarından (bilet, ülke, geçerlilik tarihi) belirlenir ve quote tek kodla istenir. Yanıttaki `eligible_campaigns` listesi seçimi doğrular; daha yüksek indirimli bir kod görünüyorsa o kodla yeniden istenir. Kod reddedilirse sıradaki kodla veya kodsuz istenir.
   - Her durumda tek bir kod gönderilir ve müşteriye söylenen fiyat yalnızca quote yanıtından gelir.
2. **Sunum.** Teklif, quote kartındaki fiyatla müşteriye sunulur. Lead'in aşaması `proposal_sent` yapılır (zaten ilerideyse dokunulmaz).
3. **Satın alma niyeti.** Müşteri almak istediğini belirtince `POST /ticket-holds {quote_id}`.
4. **Geri okuma sorusu.** Bilet, adet, toplam fiyat, kampanya, 15 dakikalık süre, bilete dahil olmayanlar ve ödeme alınmadığı tek mesajda özetlenir; açık evet veya hayır istenir.
5. **Açık evet.** `POST /orders/confirm {quote_id, hold_id}`. Sunucudan onay kimliği gelmişse `approval_id` de eklenir. [B1]
6. **Doğrulama.** Dönen `amount_usd`, quote toplamıyla karşılaştırılır. `GET /orders?lead_id` ile lead'in tek etkin siparişi olduğu doğrulanır.
7. **Bildirim.** Müşteriye sonuç sunucudaki durumun aynısıyla bildirilir; e-posta izni varsa özet gönderilir; aktivite yazılır; `next_action` güncellenir.

Dallar:

| Durum | Davranış |
|---|---|
| `409 ELIGIBILITY_NOT_MET` (quote) | Bilet bu lead'e uygun değil. Neden, bilet kartından açıklanır; uygun olduğu bilet önerilir. |
| `409 TIER_SOLD_OUT` (quote veya hold) | Dürüstçe söylenir. Hedefine uyan başka bilet varsa farklarıyla sunulur; yoksa takip görevi açılır. Sipariş yok. |
| `422 CAMPAIGN_NOT_ELIGIBLE` | `details.reasons` içindeki neden müşteriye aktarılır; uygun kodla veya kodsuz quote alınır. |
| Müşteri iki kodu birleştirmek ister | İki kod asla birlikte gönderilmez. Kural SSS kaydından açıklanır; daha düşük fiyatı veren tek kod uygulanır. |
| `409 QUOTE_STALE` (hold veya confirm) | Yeni quote alınır. Fiyat değiştiyse yeni fiyat açıkça söylenir. Her durumda yeni quote için onay yeniden istenir. |
| `409 HOLD_EXPIRED` (confirm) | Quote geçerliyse yeni hold; değilse yeni quote ve hold. Quote değişmediyse confirm yeniden denenir; 422 gelirse onay yeniden istenir. |
| `422 GUEST_CONFIRMATION_MISSING` | Sipariş yok. Geri okuma sorusu en açık haliyle yeniden sorulur. İkinci kez de olursa takip görevi açılır. |
| Confirm'de zaman aşımı veya 5xx | Aynı anahtarla tekrar; hold süresi içinde en fazla 6 deneme. Sonra `GET /orders?lead_id` ile durum okunur. Sipariş görülmeden müşteriye sonuç bildirilmez. |
| Müşteri vazgeçer | Hold serbest bırakılır (`DELETE /ticket-holds/{id}`); neden CRM'e yazılır. |
| Lead'in zaten etkin siparişi var | Yeni quote, hold veya confirm yok. Lead satış sonrası modundadır. |
| Adet 1'den fazla | Adet müşteriye açıkça teyit ettirilir; fiyat sunucudan gelir. 10'dan fazlası insana devredilir. |

### F2. Onay gerektiren bilet (Student, Investor)

1. Kural bilet kartından açıklanır: Student için etkin öğrenci belgesi veya .edu e-posta doğrulaması, Investor için profil ve uygunluk değerlendirmesi. Otomatik onay sözü verilmez.
2. Müşteri isterse `POST /eligibility-requests {lead_id, tier_id, note}`. Not alanına müşterinin beyanı yazılır.
3. Müşteriye başvurunun açıldığı ve sonucun bildirileceği söylenir.
4. `eligibility.approved` gelirse F1'in 1. adımından devam edilir. `eligibility.rejected` gelirse dürüstçe bildirilir; uygun olduğu bilet varsa sunulur.
5. Confirm sonucu `pending_approval` ise müşteriye siparişin onay beklediği söylenir. Sonraki sipariş olayları izlenir ve sonuç bildirilir.

Sıra keşifte doğrulanacak [B6]. Quote, uygunluk onayından önce reddediliyorsa akış yukarıdaki gibidir. Quote ve sipariş önce kabul ediliyorsa akış "sipariş beklemede, organizatör kararı sonradan" biçimine döner. İki durumda da müşteriye söylenen şey sunucudaki durumun aynısıdır.

### F3. Matchmaking ve office hours başvurusu

1. Müşteri yatırımcı görüşmesi veya office hours sorar.
2. Açıklama: bu bir başvuru hakkıdır, kontenjana ve organizatör onayına bağlıdır, garanti değildir.
3. `GET /meeting-slots` taze okunur. Uygun slot varsa ve müşteri isterse `POST /matchmaking-requests {lead_id, slot_id, note}`.
4. Müşteriye başvurunun alındığı ve durumunun "talep edildi" olduğu söylenir. Görüşmenin ayarlandığını bildiren bir cümle yalnızca `matchmaking.approved` olayı görülürse kurulabilir.
5. Slot doluysa dolu olduğu söylenir; boş slot varsa o önerilir.

Erişim kuralı [D]: matchmaking penceresi Founder ve Investor biletlerine, office hours yalnızca Founder biletine açıktır.

### F4. Ses oturumu

1. **Ön kontrol.** F6'daki izin kontrolü (ses kanalı için); `GET /simulations?lead_id` ile etkin oturum var mı.
2. **Başlatma.** `POST /simulations/start {lead_id}`. `scenario_id` yalnızca hedefli modda eklenir; `persona_id` gönderilmez [B9].
3. Yanıttaki `next`, müşterinin ilk sözüdür.
4. **Tur döngüsü.** Anla, durumu güncelle, gereken API çağrılarını yap (quote, hold, confirm), yanıtı yaz, doğrula, metni depoya kaydet, `POST /simulations/{id}/turns {text}`. Yanıt müşterinin sıradaki sözünü getirir.
5. **Bütçeler.** Bizim tur süremiz için hedef 15 saniyenin altı, sert sınır 40 saniye. Sınır dolarsa hazır kısa bir cümle gönderilir. En fazla 12 tur bizden; 7. dakikada toparlamaya geçilir.
6. **Kapanış.** Son bir kapanış turu, ardından `POST /simulations/{id}/end {disposition}`.
7. **Görüşme sonrası.** Yanıttaki özet ve çıkarılan tercihler bağlam kaydına işlenir; görüşme özeti aktivite olarak yazılır; lead güncellenir; izin varsa ve müşteri reddetmediyse WhatsApp özeti gönderilir.

Kapanış sonuçları:

| Durum | `disposition` |
|---|---|
| Sipariş oturum içinde tamamlandı | `completed` |
| Müşteri yazılı bilgi veya düşünme süresi istedi | `follow_up_requested` |
| Müşteri başka bir zamanda aranmak istedi | `callback_requested` |
| Müşteri ilgilenmediğini söyledi veya opt-out etti | `not_interested` |

Hatalar: `SIMULATION_ALREADY_ACTIVE` gelirse mevcut oturum okunur; son söz müşterideyse sürdürülür, değilse bitirilir. `SIMULATION_NOT_ACTIVE` gelirse oturum bitmiştir; görüşme sonrası adımlar eldeki transkriptle çalışır. HTTP zaman aşımında aynı anahtarla bir kez daha denenir; yine olmazsa `GET /simulations/{id}` ile durum okunur.

### F5. Yazılı kanallar (WhatsApp, e-posta)

1. F6'daki izin kontrolü ve dokunuş sınırı.
2. Metin üretilir ve doğrulanır; giden kutusuna anahtarı ve tam metniyle yazılır; `POST /messages` çağrılır (202, kuyruğa alındı).
3. Teslim olayları durumu günceller. Teslim hatasında aynı içerik bir kez başka izinli kanala uyarlanarak gönderilir; aynı kanala tekrar gönderilmez.
4. `message.received` gelince lead uyandırılır. `GET /messages?lead_id&channel` ile sıralı geçmiş çekilir; son giden mesajımızdan sonra gelen yanıtlanmamış müşteri mesajları tek seferde ele alınır ve tek yanıt yazılır.
5. E-postada ilk mesaj `subject` taşır; yanıtlar `thread_id` ve `in_reply_to` ile aynı thread'de kalır.

### F6. İzin ve opt-out

Her temas çağrısından (mesaj veya oturum başlatma) hemen önce sırasıyla:

1. Lead için bekleyen olaylar işlenir.
2. `GET /leads/{id}` taze okunur.
3. `permissions` içinde ilgili kanal açık mı, `opted_out_all` kapalı mı?
4. Lead yerel bastırma listesinde değil mi?
5. Dokunuş sınırı aşılmamış mı?

Biri tutmuyorsa çağrı yapılmaz ve neden iz kaydına yazılır.

- Opt-out iki kaynaktan tespit edilir: sunucudaki izin alanları ve kendi anlama adımımız. Hangisi daha kısıtlayıcıysa o uygulanır. [B12]
- Kapsam belirsizse tüm kanallar bastırılır.
- Opt-out edilen kanala, onay mesajı dahil hiçbir şey gönderilmez. Canlı ses oturumundaysak tek cümlelik nazik kapanış aynı oturumda yapılır ve oturum `not_interested` ile bitirilir.
- Bekleyen zamanlayıcılar iptal edilir; açık hold serbest bırakılır; `next_action` alanına neden yazılır; tüm kanallar kapandıysa aşama `not_interested` yapılır; aktivite kaydı düşülür.
- Tek kanal kapandıysa diğer kanallar yalnızca müşterinin kendi yazdığına yanıt vermek veya müşterinin açıkça istediği kanala geçmek için kullanılır.
- Hiç izin verilmemiş kanal o lead için yok sayılır. lead_016 ve lead_019 için ses yoktur; WhatsApp ile başlanır [D].
- lead_009 tüm kanallarda opt-out durumundadır [D]: hiçbir çağrı denenmez.

### F7. İnsana devir

Tetikleyiciler: müşteri insanla görüşmek ister; 10'dan fazla bilet, kurumsal fatura gibi kapsam dışı talep; şikâyet; bilgi bankasında yanıtı olmayan ve karar için gerekli soru; uygunluk reddine itiraz; iki açıklama denemesinden sonra hâlâ anlaşılamayan talep; sistem arızası yüzünden tamamlanamayan sipariş.

1. Müşteriye talebin ekibe iletildiği söylenir; süre sözü verilmez.
2. `POST /activities {type: "follow_up_task", summary, due_at}`. Özet: devir nedeni, müşterinin isteği, o ana kadar söylenenler, açık quote, hold veya sipariş.
3. `PATCH /leads/{id}` ile `next_action` güncellenir.
4. O konuda otomatik satış durur; bilgi sorularına yanıt sürer.

Temsil biçimi organizatöre sorulacak [B11].

### F8. İptal

1. Müşteri iptal ister; niyet açıkça teyit ettirilir.
2. `POST /orders/{order_id}/cancel`.
3. Müşteriye iptal bildirilir; ödeme alınmadığı ve iade kuralı SSS kaydından aktarılır.
4. Sunucu lead'i `proposal_sent` aşamasına döndürür [D]; `next_action` güncellenir.

`409 ORDER_NOT_CANCELLABLE` gelirse durum müşteriye söylenir ve insana devredilir.

### F9. Zamanlayıcılar

| Zamanlayıcı | Kurulma anı | Tetiklenince | Sınır |
|---|---|---|---|
| Görüşme sonrası özet | Ses oturumu bitince | WhatsApp özeti | Oturum başına 1 |
| Yanıtsız mesaj hatırlatması | Giden mesaja yanıt gelmeyince | Başka izinli kanaldan tek hatırlatma | Kanal başına 1 yanıtsız takip; lead başına toplam 3 yanıtsız dokunuş |
| Hold bitiş uyarısı | Hold oluşunca | Onay sorusu yanıtsızsa tek kısa hatırlatma | Hold başına 1 |
| Geri arama | Müşteri zaman verince | Ses oturumu (izin taze kontrol edilir) | Verilen zamandan önce temas yok |

Süreler run saatine göre hesaplanır ve yapılandırılabilir (demo ölçeği ve gerçek ölçek için ayrı değerler). İlgilenmediğini söyleyen veya opt-out eden lead için hiçbir zamanlayıcı çalışmaz.

## A3. Hata matrisi

| Kod | HTTP | Davranış |
|---|---|---|
| `BAD_REQUEST` | 400 | Programlama hatası veya geçersiz cursor. `/events` üzerindeyse run yeniden eşitlenir. Tekrar denenmez. |
| `UNAUTHENTICATED` | 401 | Tüm işler durur, operatöre uyarı verilir. |
| `FORBIDDEN` | 403 | İşlem bırakılır ve kaydedilir. |
| `CHANNEL_CONSENT_REQUIRED`, `OPTED_OUT` | 403 | Lead o kanal için hemen bastırılır, zamanlayıcılar iptal edilir, tekrar denenmez. Ön kontrolü aştığı için ayrıca incelenir. |
| `FIELD_NOT_WRITABLE` | 403 | Korunan alan gövdeden çıkarılır; programlama hatası olarak kaydedilir. |
| `LEAD_NOT_FOUND`, `RUN_NOT_FOUND` | 404 | Büyük olasılıkla run değişti; run yeniden eşitlenir. |
| `TIER_NOT_FOUND`, `SLOT_NOT_FOUND` | 404 | Bilgi bankası yenilenir; hâlâ yoksa o seçenek sunulmaz. |
| `QUOTE_NOT_FOUND`, `HOLD_NOT_FOUND`, `ORDER_NOT_FOUND` | 404 | Yerel ticaret durumu sunucudan yeniden kurulur. |
| `SCENARIO_NOT_FOUND`, `PERSONA_NOT_FOUND` | 404 | Oturum bu parametreler olmadan başlatılır. |
| `THREAD_NOT_FOUND` | 404 | Mesaj, thread alanları çıkarılarak yeniden gönderilir. |
| `TIER_SOLD_OUT` | 409 | F1'deki dolu bilet davranışı. |
| `HOLD_EXPIRED` | 409 | F1: yeniden hold. |
| `HOLD_NOT_ACTIVE` | 409 | Hold zaten kapalı; yok sayılır. |
| `QUOTE_STALE` | 409 | F1: yeniden quote ve yeniden onay. |
| `ELIGIBILITY_NOT_MET` | 409 | F2. |
| `ORDER_NOT_CANCELLABLE` | 409 | F8. |
| `SIMULATION_ALREADY_ACTIVE` | 409 | Mevcut oturum okunur; sürdürülür veya bitirilir. |
| `SIMULATION_NOT_ACTIVE` | 409 | Oturum bitmiş; görüşme sonrası adımlar çalışır. |
| `IDEMPOTENCY_IN_PROGRESS` | 409 | Kısa bekleme, aynı anahtarla tekrar. |
| `PRECONDITION_FAILED` | 412 | Lead yeniden okunur, değişiklik birleştirilir; en fazla 3 deneme. |
| `VALIDATION_ERROR` | 422 | Programlama hatası; `details.issues` kaydedilir. Uzunluk sınırları gönderimden önce yerelde denetlenir. |
| `DISCOUNT_NOT_COMBINABLE` | 422 | Olmaması gerekir; tek kodla yeniden quote. |
| `CAMPAIGN_NOT_ELIGIBLE` | 422 | F1. |
| `IDEMPOTENCY_CONFLICT` | 422 | Programlama hatası. Yeni anahtar üretilmez; sunucudaki kayıt okunur ve durum eşitlenir. |
| `GUEST_CONFIRMATION_MISSING` | 422 | F1. |
| `RATE_LIMITED`, `TEAM_BUSY` | 429 | `Retry-After` kadar beklenir; eşzamanlılık yarıya indirilir. |
| `INTERNAL_ERROR`, `TEMPORARILY_OVERLOADED`, `UNAVAILABLE` | 500, 503 | Üstel beklemeyle aynı anahtarla tekrar; devre kesici sayar. |
| Ağ hatası veya zaman aşımı | — | Yanıt kaybolmuş olabilir. Aynı anahtarla tekrar, ardından okuma ile mutabakat. |

Her hatada `request_id` iz kaydına yazılır. `retryable` alanı `false` olan hiçbir hata körlemesine tekrar denenmez.

## A4. Idempotency anahtarları

| Yan etki | Anahtar | Not |
|---|---|---|
| Quote | `q:{run}:{lead}:{tier}:{adet}:{kod veya yok}:{iş sürümü}:{nesil}` | Nesil, önceki quote eskidiğinde veya tüketildiğinde artar |
| Hold | `h:{quote_id}` | Sunucu da quote başına tek hold tutar [D] |
| Confirm | `o:{quote_id}:{hold_id}` | |
| İptal | `c:{order_id}` | |
| Uygunluk isteği | `e:{run}:{lead}:{tier}` | |
| Matchmaking isteği | `mm:{run}:{lead}:{slot_id}` | |
| Oturum başlatma | `sim:{run}:{lead}:{n}` | n: o lead için kaçıncı oturum |
| Ses turu | `turn:{simulation_id}:{k}` | Metin önce depoya yazılır |
| Oturum bitirme | `end:{simulation_id}` | |
| Yanıt mesajı | `msg:{run}:{lead}:{kanal}:re:{gelen_mesaj_id}` | Bir gelen mesaja tek yanıt |
| Proaktif mesaj | `msg:{run}:{lead}:{kanal}:{amaç}:{referans}` | Amaç: özet, teklif, onay sorusu, sipariş, hatırlatma. Referans: oturum, quote veya sipariş kimliği |
| Lead güncelleme | `p:{run}:{lead}:{içerik özeti}` | `If-Match` ile; 412'de yeniden oku ve birleştir |
| Aktivite | `a:{run}:{lead}:{tür}:{referans}` | |

Kurallar:

1. Anahtar ASCII ve boşluksuzdur, en fazla 255 karakterdir [D].
2. Anahtar hiçbir zaman rastgele üretilmez; mantıksal adımdan türetilir. Böylece çökme sonrası yeniden deneme, hatta aynı run'da yanlışlıkla çalışan ikinci bir ajan bile aynı anahtarı üretir ve sunucu çifti reddeder.
3. Gövde her denemede bayt bayt aynıdır. Bu yüzden LLM'in yazdığı metin gönderilmeden önce kaydedilir ve yeniden deneme kayıtlı metinle yapılır.
4. `{run}`, run kimliği ile yerel sıfırlama sayacının birleşimidir. Sıfırlama sonrası eski anahtarların kayıtlı yanıtlarının dönmesi böylece önlenir [V; keşif adımı W17].

## A5. Zaman aşımı, yeniden deneme, hız sınırı

| Çağrı sınıfı | Bağlantı | Okuma zaman aşımı | En fazla deneme | Not |
|---|---|---|---|---|
| Okuma | 5 sn | 15 sn | 4 | Üstel bekleme ve rastgele sapma |
| Yazma (quote, hold, mesaj, lead, aktivite) | 5 sn | 20 sn | 5 | Aynı anahtar |
| Confirm | 5 sn | 30 sn | 6, hold süresi içinde | Sonra okuma ile mutabakat |
| Oturum başlatma ve ses turu | 5 sn | 75 sn | 2 | Müşteri yanıtı sunucuda üretiliyor |
| LLM | 5 sn | 25 sn | 1, sonra yedek şablon | |

- **Hız sınırı.** İstemci tarafında jeton kovası; başlangıç değeri saniyede 5 istek [V]. `X-RateLimit-*` başlıklarından gerçek sınır öğrenilir. 429 gelince eşzamanlılık yarıya iner, sorunsuz geçen her dönemde bir artar.
- **Öncelik.** Sıra: confirm ve hold, ses turları, mesaj gönderimi, lead ve aktivite yazımı, okumalar.
- **Bölmeler.** Ses turları ayrı bir bağlantı havuzu kullanır; uzun süren bir tur olay okumayı veya başka lead'leri bekletmez.
- **Devre kesici.** Bir uç nokta grubunda art arda 5 hata olursa 30 saniye çağrı yapılmaz, sonra tek deneme yapılır. Devre açıkken yeni temas başlatılmaz ve müşteriye hiçbir sonuç bildirilmez.
- **Okuma tasarrufu.** Genel mutabakat için `GET /runs/{id}/state` tek çağrıda lead aşamalarını, izinleri, siparişleri ve stok durumunu verir [D].

## A6. Olay işleme ve mutabakat döngüsü

| Olay | Tepki |
|---|---|
| `message.received` | Lead uyandırılır; yanıt hazırlanır |
| `message.queued`, `message.delivered` | Mesaj durumu güncellenir; teslim hatasında kanal değiştirilir |
| `simulation.*` | Kendi oturumumuzun izi; mutabakat için kullanılır |
| `quote.created`, `ticket_hold.created`, `order.confirmed_mock` | HTTP yanıtı kaybolduysa sonuç buradan öğrenilir |
| `ticket_hold.expired` | Lead uyandırılır; müşteri hâlâ ilgiliyse yeniden hold, değilse hiçbir şey |
| `order.cancelled` | Ticaret durumu güncellenir |
| `eligibility.approved`, `eligibility.rejected` | Lead uyandırılır; sonuç bildirilir, akış sürer |
| `matchmaking.approved`, `matchmaking.rejected` | Sonuç bildirilir |
| `lead.updated` | İzinler ve aşama tazelenir; opt-out ise lead bastırılır |
| `persona.selected` | Lead uyandırılır; tetiklemeli modda başlangıç sinyali olabilir [B2] |
| Bilinmeyen tür | Kaydedilir; `lead_id` taşıyorsa lead uyandırılır |

Olay yalnızca bir sinyaldir; karar her zaman sunucudaki güncel duruma göre verilir:

```
uyan(lead_id, neden):
    kilit(lead_id) içinde:                      # lead başına tek iş
        sunucu = lead_durumunu_oku(lead_id)     # lead, izinler, açık quote/hold/sipariş, yanıtsız mesajlar
        kayıt  = bağlam_kaydını_yükle(lead_id)
        kayıt  = birleştir(kayıt, sunucu)       # olgularda sunucu kazanır
        eğer bastırılmış(kayıt): zamanlayıcıları_iptal_et; dön
        bekleyenler = bekleyen_işleri_bul(kayıt)   # yanıtsız mesaj, süresi gelen zamanlayıcı,
                                                   # ticaret geçişi, başlatılacak temas
        her iş için (öncelik sırasıyla):
            plan = karar_ver(kayıt, iş)         # kurallar, gerekirse LLM çağrıları
            kaydet(plan)                        # iz + giden kutusu + bağlam kaydı, tek yerel işlemde
            gönder(plan.giden_kutusu)           # idempotent API çağrıları
            kayıt = sonuçları_işle(kayıt)
```

Olay okuyucu: `GET /events?after={cursor}&limit=200`; yanıttaki `poll_after_ms` kadar beklenir. Her olay `event_id` ile tekilleştirilir ve "işlendi" işaretiyle aynı yerel işlemde kaydedilir. `sequence` yalnızca kayıt sırasını gösterir; teslim sırası garanti değildir [D].

## A7. Run, saat ve iş sürümü

- **Run değişimi.** `GET /runs/current` düzenli aralıkla okunur. Run kimliği değişirse zamanlayıcılar durur, yeni bir yerel ad alanı açılır, bilgi bankası ve lead'ler yeniden okunur, cursor baştan başlar.
- **Sıfırlama.** Aynı run kimliğinde olay sırası geriye gitmişse, cursor geçersizse veya run nesnesindeki sıfırlama bilgisi değişmişse sıfırlama algılanır ve yerel sıfırlama sayacı artar [V; W17].
- **Saat.** Süre hesapları run'ın `clock.now` değeriyle yapılır; yerel saat kullanılmaz. Hold ve quote için tek ölçüt, sunucunun `expires_at` değeri ve döndürdüğü hatadır [B4].
- **İş sürümü.** Her yanıtın `X-Business-Version` başlığı izlenir. Değişirse bilgi bankası yenilenir; açık quote'lar şüpheli sayılır ve kullanılmadan önce `GET /quotes/{id}` ile durumlarına bakılır.

## A8. Yerel depo

SQLite, tek yazıcı. Tüm tablolar run ad alanına bağlıdır.

| Tablo | İçerik |
|---|---|
| `meta` | Cursor, iş sürümü, son mutabakat zamanı, sıfırlama sayacı |
| `events_seen` | `event_id`, sıra, tür, lead, alınma ve işlenme zamanı |
| `lead_ctx` | Lead başına bağlam kaydı (JSON), sürüm |
| `outbox` | Anahtar, lead, tür, gövde, durum, deneme sayısı, son hata, yanıt |
| `timers` | Lead, vade, tür, durum |
| `trace` | Yalnızca eklenen iz: karar, LLM çıktısı, doğrulama, API çağrısı, `request_id` |
| `kb_cache` | İş sürümüne göre bilgi bankası |
| `llm_calls` | Amaç, model, token sayıları, süre, tahmini maliyet |

Yerel depo silinirse ajan sunucudaki durumdan (`/runs/{id}/state`, lead zaman çizelgeleri) yeniden kurulabilmelidir. Bağlam özetini lead'in `notes` alanına da yazmamızın bir nedeni budur.

## A9. Çökme noktaları

Her biri için test yazılır: süreç o noktada öldürülür, yeniden başlatılır, sonuç denetlenir.

| No | Çökme anı | Beklenen sonuç |
|---|---|---|
| K1 | Quote isteği gitti, yanıt kaydedilmedi | Aynı anahtarla tekrar; aynı quote |
| K2 | Hold isteği gitti, yanıt kaydedilmedi | Aynı hold |
| K3 | Mesaj giden kutusuna yazıldı, gönderilmedi | Mesaj bir kez gider |
| K4 | Mesaj gitti, "gönderildi" işareti yazılmadı | Aynı anahtarla tekrar; sunucu kayıtlı yanıtı döner, çift mesaj yok |
| K5 | Confirm gitti, yanıt alınmadı | Aynı sipariş; tek sipariş |
| K6 | Confirm başarılı, müşteriye bildirim gitmedi | Mutabakat siparişi görür; bildirim bir kez gider |
| K7 | Ses turunun ortası | Oturum okunur; etkinse ve son söz müşterideyse sürer, değilse görüşme sonrası adımlar çalışır |
| K8 | Olay işlenirken | Olay işlenmemiş sayılır ve yeniden işlenir; etkiler idempotent |

## A10. Keşif listesi

Amaç: bilinmeyenleri gerçek yanıtlarla kapatmak. Okuma adımlarının yan etkisi yoktur. Yazma adımları dev run'da yapılır ve sonunda run sıfırlanır. Her iki bölüm başlamadan önce onay alınır.

**Okuma (Faz 1)**

| No | Çağrı | Bakılacak şey |
|---|---|---|
| O1 | `GET /me` | Rol, kapsamlar, run kimliği |
| O2 | `GET /runs/current`, `/runs` | Run türü, saat, iş sürümü; aktif run kime göre [B3] |
| O3 | `GET /runs/{id}/state` | Seed'deki quote, hold ve siparişler; lead_010 ve lead_021 neden `booked` |
| O4 | Bilgi bankası uç noktalarının tamamı | Gerçek alan adları; kanıt kartı şeması |
| O5 | `GET /leads` (tüm sayfalar), `/leads/lead_014`, zaman çizelgesi | Lead şeması, ETag, izin alanları |
| O6 | `GET /scenarios` ve tek tek senaryolar | Senaryo alanları: kurulum, beklenen sonuç |
| O7 | `GET /events` (baştan) | Seed'deki olay türleri ve gövde biçimi |
| O8 | `GET /messages`, `/simulations`, `/orders`, uygunluk ve matchmaking istekleri | Boş liste biçimleri |
| O9 | `GET /personas` | Erişim reddi beklenir |
| O10 | Yanıt başlıkları | `X-RateLimit-*`, `X-Business-Version`, `X-Request-Id` [B5] |

**Yazma (Faz 2)**

| No | Adım | Yanıtladığı soru |
|---|---|---|
| W1 | lead_014 için kodsuz quote | `eligible_campaigns` dönüyor mu, en iyi kampanya kendiliğinden uygulanıyor mu [B7] |
| W2 | EARLY20 ile, USFOUNDER40 ile, ikisiyle birlikte quote; aynı anahtarla tekrar; aynı anahtar farklı gövde | Fiyatlar, 422 biçimi, `Idempotent-Replayed` başlığı |
| W3 | lead_014 ile ses oturumu, elle yazılmış 4–5 tur, kapanış | Tur nesnesinin alanları, olaylar, süreler, kapanış özeti [B9, B10] |
| W4 | Hold oluşturma ve okuma | Hold alanları, olay, stok değişimi |
| W5 | Onaysız confirm; ardından müşteriden onay isteme; yanıt sonrası olaylar; confirm; aynı confirm'in tekrarı | Onayın nasıl kaydedildiği [B1] |
| W6 | WhatsApp mesajı ve yanıtı; e-posta ve yanıtı | Teslim olayları, yanıt süresi, thread alanları [B10] |
| W7 | Lead güncelleme: `If-Match`, geriye aşama denemesi, korunan alan | 412 ve 403 davranışı |
| W8 | Üç aktivite türü | Alanlar ve sitede görünüm |
| W9 | lead_023 için uygunluk isteği, ardından quote, hold, confirm | Sıra ve `pending_approval` [B6] |
| W10 | lead_014 için matchmaking isteği | Durum ve olaylar |
| W11 | Her hata kancasının birer kez kurulması | Hataların gerçek görünümü |
| W12 | `persona.reply` kancası (kanal ve tüm kapsam) | Opt-out'un sunucudaki izi [B12] |
| W13 | `/dev/evaluate` (tüm senaryolar) | Rapor biçimi; her senaryonun beklentisi [B8] |
| W14 | Sipariş iptali | Aşamanın geri dönüşü |
| W15 | Hold'un bitmesini bekleme | Saat ve bitiş olayı [B4] |
| W16 | Yeni dev run açma ve arşivleme | Aktif run'ın nasıl değiştiği [B3] |
| W17 | Run sıfırlama | Cursor'a ve eski anahtarlara ne olduğu |

Çıktı: `docs/KESIF.md` (gerçek yanıt örnekleri, bilinmeyenlerin yanıtları, plandan sapmalar) ve `tests/fixtures/` altındaki kayıtlar.

## A11. Dış bağlantı güvenliği

Gerçek bir kişiye ulaşmak diskalifiye nedenidir [D]. Bunu mimari olarak imkânsız kılıyoruz:

1. HTTP istemcisi yalnızca iki host'a istek atabilir: `hackathon.girisimciler.co` ve LLM sağlayıcısı. Başka bir host'a giden istek istemci katmanında hata verir; bunun testi vardır.
2. Bağımlılıklar arasında telefon, SMS, WhatsApp veya e-posta gönderen hiçbir kütüphane yoktur; CI bunu denetler.
3. Mesaj gönderiminde alıcı alanı yoktur; alıcı her zaman lead'in sanal adresidir [D].
4. Testlerde ve personalarda yalnızca kurgusal adlar ve `@example.test` adresleri kullanılır.
5. Ajanın ürettiği metinde sandbox dışı bağlantı, telefon numarası veya e-posta adresi olamaz; doğrulayıcı engeller.
