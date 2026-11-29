# Köprü: Global Connect bilet satış ajanı

Takım MDCB. Global Connect Diaspora AI Sales Challenge için geliştirilen outbound satış ajanı. Köprü,
organizatörün sandbox API'si üzerinden sentetik müşterileri sanal sesli oturumda arar, sanal WhatsApp ve
e-postayla takip eder, CRM'i günceller, teklif alır, yer ayırır ve sipariş açar.

> Kırmızı çizgi: sandbox dışına hiçbir istek gönderilmez ve gerçek kişisel veri kullanılmaz. Gerçek sandbox'a
> bağlanmak kod düzeyinde kilitlidir; kilit yalnızca `agent/.env` içindeki açık ayarla açılır.

## Sonuç

| Ölçüm | Sonuç |
|---|---|
| Gerçek sandbox, 10 açık senaryo (Agent Testing Lab) | İlk koşu 6/10; düzeltmelerden sonra beş ayrı sıfırlamada 10/10 |
| Gerçek sandbox, rastgele müşterilerle toplu koşu | 29 Kasım: dilim dilim yüzlerce yeni müşteri, ayrıntı [docs/DURUM.md](docs/DURUM.md) |
| Çevrimdışı testler | 844 geçiyor |
| 1.000 yapay müşterili karne | Kural ihlali 0, kaçan satış 0 |
| Aynı görev 8 farklı koşulda, 200 görev | Hepsi geçiyor |

Rakamların kaynağı, nasıl yeniden üretilecekleri ve ölçülmemiş olanlar: [docs/KANIT.md](docs/KANIT.md).
Skor kayıtları: [docs/skor-kayitlari.md](docs/skor-kayitlari.md).

## Temel fikir: kod karar verir, model anlar

Dil modeli müşterinin mesajını sabit bir şemaya çevirir (ne sordu, itirazı ne, satın almak istiyor mu,
iletişimi kapattı mı). Hangi adımın atılacağına kod karar verir; fiyat, bilet, onay ve kural cümlelerini
şablonlar yazar. Modelin yazabildiği tek serbest şey yanıtın başına eklenen kısa bir karşılama cümlesidir ve
o da ayrı bir denetimden geçer. Böylece model yanılsa bile yanlış fiyat, uydurulmuş kampanya, verilmemiş bir
söz ya da çift sipariş dışarı çıkamaz.

```mermaid
flowchart LR
    M["Müşteri mesajı<br/>(ses / WhatsApp / e-posta)"] --> R["Gizleme<br/>kart, telefon, e-posta silinir"]
    R --> U1["Kural tabanlı anlayıcı"]
    R --> U2["Dil modeli<br/>Claude ya da OpenAI uyumlu API"]
    U1 --> MG["Birleştirme<br/>riskli alanda temkinli taraf"]
    U2 --> MG
    MG --> E["Karar motoru<br/>sıradaki adım"]
    S[("Sunucu durumu<br/>lead, teklif, stok, izin")] --> E
    E --> T["Şablonlar<br/>tutar yalnızca teklif yanıtından"]
    T --> V{"Doğrulayıcı<br/>15 kural"}
    V -- geçti --> O["Gönder<br/>idempotency anahtarıyla"]
    V -- engellendi --> F["Güvenli yanıt<br/>+ ekibe görev"]
```

Model yanıt vermezse, süre aşılırsa ya da bozuk JSON dönerse kural tabanlı anlayıcının sonucu kullanılır;
ajan durmaz. Opt-out için iki anlayıcıdan hangisi daha kısıtlayıcıysa o geçerlidir. "Evet, alıyorum" yalnızca
sipariş özeti okunup onay sorulduktan sonra onay sayılır; bunu da model değil kod denetler.

## Bir müşterinin yolculuğu

```mermaid
sequenceDiagram
    autonumber
    participant K as Köprü
    participant API as Sandbox API
    participant C as Sanal müşteri
    K->>API: GET /runs/{id}/state (izinler, aşama)
    alt opt-out ya da ses izni yok
        K-->>K: temas edilmez, yazılı kanala bakılır
    else ses izni var
        K->>API: POST /simulations/start
        API->>C: persona görüşmeyi açar
        loop her tur
            C->>K: müşterinin sözü
            K->>K: anla, karar ver, şablonla yaz, doğrula
            K->>API: POST /simulations/{id}/turn
        end
        K->>API: POST /quotes (fiyat sunucudan)
        K->>API: POST /holds (yer ayırma)
        C->>K: "Evet, alıyorum"
        K->>API: POST /orders/confirm (tek sipariş)
        K->>API: PATCH /leads, CRM aktivitesi
        K->>API: WhatsApp / e-posta özeti
    end
```

Kanallar arasında bağlam kaybolmaz: bütçe, rol, amaç, itirazlar ve verilen teklif her müşterinin kaydında
tutulur; WhatsApp'a geçen müşteriye sesli görüşmede söylediği yeniden sorulmaz.

## Güvenilirlik: aynı iş iki kez yapılmaz

```mermaid
flowchart TD
    A["Adım: teklif / hold / sipariş / mesaj / tur"] --> K["Adımdan türeyen anahtar<br/>run + lead + adım + sıra"]
    K --> OB[("Outbox (SQLite)")]
    OB -->|daha önce bitti| D["Kayıtlı yanıt döner<br/>istek yinelenmez"]
    OB -->|yeni ya da yarım| H["İstek Idempotency-Key ile gider"]
    H -->|yanıt kayboldu| H
    H -->|429| W["Retry-After kadar beklenir"]
    W --> H
    H -->|başarılı| OB
```

- Olay yalnızca "şu müşteriye bak" sinyalidir; karar her uyanışta sunucudaki güncel duruma göre verilir.
  Olay iki kez gelse ya da sırası karışsa sonuç değişmez.
- Sipariş onayı yanıtı kaybolursa ajan siparişi yeniden açmaz; sunucudan geri okur.
- Süreç ortada ölürse `recover` yarım kalan müşterileri sunucudaki durumdan devam ettirir.

## Doğrulayıcı (giden her metin)

| Kural | Neyi engeller |
|---|---|
| V1 | Sunucudan gelmeyen tutar, yüzde ya da "bedava" iddiası |
| V2 | Bilinmeyen kampanya kodu; birleştirilemeyen iki kodun birlikte uygulanması |
| V3 | Vaat dili ve garanti edilmeyen sonuç (yatırımcı görüşmesi, vize, yatırım) |
| V4 | Olmayan sipariş ya da yer ayırma varmış gibi konuşmak |
| V5 | Uçak, otel ya da seyahat masrafı dahilmiş gibi konuşmak |
| V6 | Onay olmadan görüşme ayarlandığını söylemek |
| V8 | Kanıtsız aciliyet; kayıtla uyuşmayan stok sayısı |
| V10 | Addan cinsiyet çıkaran hitap |
| V11 | Müşterinin zaten verdiği bilgiyi yeniden sormak |
| V12 | Müşterinin dilinden farklı dilde yanıt |
| V13 | Kanal için fazla uzun metin |
| V14 | İlk mesajda yapay zekâ olduğunu söylememek; insan olduğunu iddia etmek |
| V15 | Sandbox dışı bağlantı, adres ya da numara |
| V16 | Fiyat adımı olmayan bir turda tutar geçmesi |
| V17 | Ödeme bilgisi ya da bağlantısı istemek; ödeme alınmış gibi konuşmak |

Engellenen metnin yerine olgu içermeyen güvenli bir yanıt gider ve ekibe takip görevi açılır.

## Kod haritası

```mermaid
flowchart TB
    CLI["cli.py / run.py<br/>doctor, run --lead, run --all, recover"] --> AG
    subgraph runtime
        AG["agent.py<br/>uyanış döngüsü, kanallar, ses oturumu"] --> EN["engine.py<br/>karar motoru"]
        AG --> EF["effects.py<br/>idempotent yan etkiler"]
        EF --> ST["store.py<br/>SQLite: bağlam, outbox, iz"]
    end
    subgraph llm
        UN["understanding.py<br/>kural tabanlı anlayıcı"]
        CL["claude.py<br/>Claude + birleştirme"]
        OA["openai_compat.py<br/>DeepSeek / GPT uyumlu"]
        TP["templates.py<br/>yanıt şablonları"]
    end
    subgraph domain
        DC["decision.py, moves.py<br/>adım türleri"]
        CM["commerce.py<br/>teklif, hold, sipariş"]
        CX["context.py<br/>müşteri bağlamı"]
    end
    EN --> UN & CL & OA & TP & DC & CM & CX
    EN --> VR["guard/verifier.py<br/>doğrulayıcı"]
    EN --> KB["kb/knowledge.py<br/>bilet, SSS, kampanya kayıtları"]
    EF --> SB["sandbox/client.py<br/>HTTP, 429, Retry-After, ETag"]
```

| Klasör | İçerik |
|---|---|
| `agent/src/kopru/` | Ajanın kendisi (yaklaşık 6.000 satır Python) |
| `agent/fake_sandbox/` | Sandbox'ın çevrimdışı kopyası ve 1.000 yapay müşteri; testler buna karşı koşar |
| `agent/tests/` | 844 test; üç yanıt biçiminde (site, docs, lean) |
| `agent/evals/` | Karne, tekrar turu, canlı koşu ve toplu canlı koşu araçları |

## Çalışma modları

| Mod | Ne yapar |
|---|---|
| `targeted` | Yalnızca verilen müşterilerle çalışır (`run --lead ID`); demo ve Test Lab için |
| `triggered` | Sunucudan gelen olaylara yanıt verir (müşteri yazdı, onay kaydedildi) |
| `autopilot` | Uygun tüm müşterilere ulaşır (`run --all`); izni olmayana ve opt-out olana dokunmaz |
| `dry` | Hiçbir yazma isteği atmaz; ne yapacağını gösterir |

Ajanın davranışında müşteri kimliğine, senaryo numarasına ya da segmente göre özel bir kural yoktur; her
müşteri aynı yayımlanmış kurallarla işlenir.

## Kurulum ve çevrimdışı çalıştırma

Python 3.11 veya üstü gerekir. Aşağıdaki komutlar gerçek sandbox'a ve model API'sine hiçbir istek atmaz.

```powershell
cd agent
pip install -e ".[dev,llm]"
python -m pytest -q
python evals/scorecard.py 1000 7
python evals/reliability.py 200 8 1
python evals/replay.py lead_014 "Buyrun." "Fiyat ne kadar?"
```

## Gerçek sandbox'ta çalıştırma

`agent/.env.example` dosyası `agent/.env` adıyla kopyalanır; sandbox anahtarı, kilit ayarı ve model anahtarı
oraya yazılır. `.env` asla commit'lenmez.

```powershell
cd agent
python run.py doctor
python evals/live_run.py run lead_014 sc_08
python evals/live_batch.py 20 4
```

`doctor` ayarları ve kilidin durumunu gösterir, ağa çıkmaz. `live_run` bir müşteri için ajanı gerçek
sandbox'ta çalıştırır. `live_batch` henüz temas edilmemiş, izni açık rastgele müşterilerle toplu koşu yapar ve
her görüşmenin dökümünü `.kesif/` altına yazar.

Model seçimi `.env` ile yapılır:

```
KOPRU_LLM_BACKEND=claude      # ANTHROPIC_API_KEY ile
KOPRU_LLM_BACKEND=openai      # OpenAI uyumlu API: KOPRU_LLM_BASE_URL, KOPRU_LLM_MODEL, KOPRU_LLM_API_KEY
KOPRU_LLM_BACKEND=rules       # model yok, yalnızca kurallar (çevrimdışı)
```

## Teslimler

| Beklenen | Nerede |
|---|---|
| Çalışan ürün ve kısa canlı demo | [agent/](agent/README.md), demo akışı [docs/DEMO.md](docs/DEMO.md) |
| Kaynak kod | Bu depo |
| Tek sayfalık teknik açıklama ve bilinen sınırlamalar | [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md) |
| Seçilen track için ölçülebilir kanıt | [docs/KANIT.md](docs/KANIT.md) |
| İncelenebilir lead durumu, olaylar ve sipariş sonuçları | [docs/kanit-raporu.html](docs/kanit-raporu.html) |
| Agent Testing Lab'de ölçümlü açık test çalışması | [docs/skor-kayitlari.md](docs/skor-kayitlari.md) |
| Sunum | [docs/Kopru-sunum.pdf](docs/Kopru-sunum.pdf), [docs/sunum.html](docs/sunum.html) |
| Takım kılavuzu | [docs/Kopru-nasil-calisir.pdf](docs/Kopru-nasil-calisir.pdf) |

## Diğer klasörler

| Yol | İçerik |
|---|---|
| [docs/](docs/DURUM.md) | Tek sayfa, kanıt, demo akışı, skor kayıtları, güncel durum |
| [plan/](plan/PLAN.md) | Ana plan ve ekleri: API akışları, konuşma tasarımı, test, demo |
| [site/](site/README.md) | Yarışma sitesinin ve API sözleşmesinin okunmuş notları |
| [playbook/](playbook/kitap-notlari.md) | Satış ve sistem kitaplarından çıkarılan kural seti |

## Bilinen sınırlamalar

- Gizli jüri senaryoları ölçülemedi; açık senaryolarda ve rastgele müşterilerde ölçüldü.
- Konuşmanın gövdesini şablonlar yazdığı için üslup zaman zaman kalıp gibidir.
- Yatırımcı personalarında satış düşük: bütçeleri Investor Pass fiyatının altında kalıyor.
- Aynı run'da iki ajan süreci aynı anda çalıştırılmamalıdır.
- Tam liste [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md) içinde.
