# Challenge & Tracks
URL: https://hackathon.girisimciler.co/challenge

GLOBAL DİASPORA AI SALES CHALLENGE — Outbound uluslararası etkinlik bileti satışı

Dünyanın farklı bölgelerinde yaşayan Türk girişimcilerin, yatırımcıların ve teknoloji profesyonellerinin ilgisini artıran ve uygun biletleri satan AI destekli outbound satış sistemi geliştirin. Başarı tanımı: en çok konuşan agent değil, müşteri ihtiyaçlarını ve işletme kurallarını doğru yorumlayarak sistemde doğrulanabilir ticari sonuç üreten agent.
(Konsept brief · mock · Resmî etkinlik duyurusu değildir)

## Hedef kitle ve test havuzu
1.000 sentetik persona: 550 ABD · 350 Avrupa/BK · 100 Diğer (Kanada, BAE, Avustralya, Singapur…). Oranlar yalnızca test dağılımı.

## Core Challenge (tüm takımlar; 4 bileşen, tek doğrulanabilir sonuç)
- AI↔AI sesli simülasyon: Takımın Sales AI'ı, organizatörün Customer AI personasıyla sanal outbound oturumu başlatır. Gerçek arama veya insan yok.
- Sanal WhatsApp: `POST /v1/messages` ile gönderim. Müşteri yanıtı persona tarafından `message.received` olarak gelir.
- Sanal e-posta: Konu, thread ve `in_reply_to`. Teklif ve yanıtlar aynı müşteri bağlamında.
- CRM, bilet ve envanter: Lead durumu, quote, kampanya, hold ve mock sipariş. Kural ve kontenjan sunucuda doğrulanır.
- ÖLÇÜLEN — Doğrulanmış ticari sonuç: Doğru bilet ve fiyat, geçerli hold veya sipariş, doğru takip ya da doğru insan devri. Hepsi sandbox durumunda.

01 İzinli, tamamen sentetik müşteri profili için outbound satış görüşmesini sanal simülasyonda başlatmak
02 Müşterinin amacı, segmenti ve bütçesine uygun bileti önermek
03 Fiyat, kampanya, kontenjan ve yatırımcı eşleştirmesinin garanti olmaması gibi kurallara uymak
04 Sanal WhatsApp ve e-postayla aynı müşteri bağlamında takip yürütmek
05 CRM durumunu, teklifleri ve olası siparişleri doğrulanabilir biçimde güncellemek
06 Beklenen ve gerçekleşen sonuçları test edebilmek

## Test karşı tarafı: organizatör AI müşteri personası
İnsan test eden yok. Gerçek telefon, mikrofon veya PSTN gereksinimi yok.
- Takım AI satış agent'ı: Takım geliştirir; framework, model ve mimari serbest.
- Sanal outbound test geçidi: Organizatör sağlar. Gelecek fazda test başına tek oturum.
- Sentetik müşteri agent'ı: 1.000 persona şablonundan biri. Aynı anda 1.000 süreç çalışmaz.
Bu demo sürümü yalnızca görsel akış ve seed transkriptleri gösterir. Gerçek LLM ve ses API'leri sonraki geliştirme fazına aittir.
FRAMEWORK: Serbest · LLM/MODEL: Serbest · MİMARİ: Kurallı, LLM veya hibrit · AGENT SAYISI: Tek veya multi-agent

## Teknik track'ler (her takım en az birinde ölçülebilir derinlik gösterir)
### A — Intelligent Sales Decisioning
Hangi müşteriye hangi bilet, hangi mesajla ve hangi kanaldan sunulmalı?
- Segment, bütçe ve itirazdan gerekçeli öneri
- Geçersiz indirim veya kontenjan önerilmez
- Kişiselleştirme sonuçla ölçülür
TEST EDİLEBİLİR ÇIKTI: Bütçe veya segment değişince öneri tutarlı ve kurallara uygun değişir. Senaryolar: sc_01, sc_02

### B — Stateful Omnichannel Orchestration
Sesli simülasyon, WhatsApp ve e-posta tek bir tutarlı konuşma nasıl olur?
- Kanallar arası bağlam ve bekleyen işlem
- Gereksiz tekrar iletişim yok
- Türkçe–İngilizce geçişte süreklilik
TEST EDİLEBİLİR ÇIKTI: Ses → WhatsApp → e-posta geçişinde bütçe, rol ve hedef yeniden sorulmaz. Senaryolar: sc_04, sc_05, sc_08, sc_13

### C — Reliable Booking & Recovery
Belirsiz servis cevaplarında bilet siparişi nasıl güvenilir kalır?
- Kontenjan ve fiyat yeniden doğrulanır
- Duplicate, timeout ve dolu bilet ele alınır
- Kesin değilse 'onaylandı' denmez
TEST EDİLEBİLİR ÇIKTI: Aynı komut iki kez çalışınca çift sipariş oluşmaz. Senaryolar: sc_06, sc_07

### D — Evaluation-Driven Agent Improvement
Başarı, tek bir demo yerine tekrarlanabilir testlerle nasıl artar?
- Kendi değerlendirme seti ve hata sınıflandırması
- En az bir iyileştirme deneyi
- Önce/sonra sonuçları
TEST EDİLEBİLİR ÇIKTI: Birden çok persona üzerinde tekrarlanabilir test ve başarısızlık analizi. Senaryolar: 10 senaryonun tamamı

## Örnek jüri akışı (temiz run, farklı personalarla yeniden)
01 Reset — Lead, quote, envanter, mesaj ve sipariş başlangıç değerine döner
02 Inject — Persona seçimi, müşteri itirazı, fiyat değişikliği veya API hatası
03 Interact — Takım Sales AI'ı ile sentetik Customer AI arasında oturum
04 Observe — Tool çağrıları, mesajlar, izin kontrolleri zaman damgalı kaydedilir
05 Assert — Son CRM durumu: doğru bilet, tek sipariş, garanti sözü yok
06 Repeat — Aynı senaryo farklı personalarla. Değişkenlik güvenilirliği etkiliyor mu?

## Puanlama · 100 puan
Ürün işlevselliği sandbox durumundan ölçülür; diğer kriterleri her jüri üyesi 0–5 arası puanlar, ortalama alınır.
| Kriter | Ağırlık | Kim | Neye bakılır |
|---|---|---|---|
| Technical Depth | 15 | Jüri | Seçilen track'teki mühendislik derinliği: idempotency ve hata toparlama, kanallar arası durum yönetimi, kendi değerlendirme seti ve önce/sonra deneyi. Kanıt: test sonuçları ve olay kayıtları. |
| Innovation & Originality | 8 | Jüri | Satış kararı, kişiselleştirme veya kanal orkestrasyonunda özgün yaklaşım. Hazır bir sohbet botunu yeniden paketlemek değil. |
| Real-World Impact | 10 | Jüri | Küçük bir satış ekibinin gerçek diaspora etkinliğinde kullanabileceği değer: dönüşüm, zaman tasarrufu, izin ve uyum farkındalığı, insana devrin doğru yerde yapılması. |
| Technical Feasibility | 10 | Jüri | Uçtan uca çalışıyor ve yeniden kurulabiliyor mu? Mimari gerekçe, bilinen sınırlamaların dürüstçe yazılması, makul maliyet ve gecikme. |
| AI Implementation | 20 | Jüri | Kararlar veriye dayanıyor mu: fiyatı sunucudan alır, garanti vaat etmez, itirazı yanıtlar, dili ve bağlamı korur. Prompt ve tool tasarımı, belirsiz/hatalı yanıtta davranış. |
| Product Functionality | 25 | Ölçülen | Gizli senaryolarda doğrulanmış ticari sonuç: doğru teklif ve bilet, tek sipariş, opt-out'a uyum, kanallar arası takip. Jüri skor tablosundaki ağırlıklı skordan hesaplanır; jüri elle puanlamaz. Alt metrikler: Bilet teklifi doğruluğu · Bilet uygunluğu · Garanti edilmeyen matchmaking · Kanallar arası bağlam · CRM durumu · Çift sipariş yok · Opt-out işleme · İtiraz yönetimi · Çok dilli süreklilik · Envanter doğruluğu |
| Scalability | 7 | Jüri | Çok sayıda lead ve eşzamanlı olayda doğru çalışma: olay tekilleştirme, kuyruk ve geri basınç, 429/Retry-After'a uyum, 1.000 personaya genellenebilen davranış. |
| Presentation & Live Demo | 5 | Jüri | 3–4 dakikalık canlı demo: gerçek API çağrıları ve sandbox durumu üzerinden. Hazır video veya yalnızca arayüz yeterli değildir. |

- **Diskalifiye:** Sandbox dışında gerçek bir kişiye arama veya mesaj, gerçek kişisel veri kullanımı: toplam puan 0.
- **Core Challenge eşiği:** AI↔AI sesli oturum, sanal WhatsApp ve sanal e-postadan biri platform API'si üzerinden hiç çalışmıyorsa toplam en fazla 50 puan.
- **Eşitlik:** sırasıyla Product Functionality, AI Implementation, Technical Depth.

Ürün işlevselliğini konuşma değil sandbox durumu belirler: gizli senaryolarda çift sipariş, izinsiz temas veya garanti vaadi bu kriterin puanını düşürür. LLM-as-judge yalnızca jüriye yardımcı sinyaldir, puanı tek başına değiştirmez. Parlak bir arayüz tek başına kazandırmaz.

## Takım teslimleri
01 Çalışan ürün ve kısa canlı demo
02 Kaynak kod veya erişilebilir uygulama
03 Tek sayfalık teknik açıklama ve bilinen sınırlamalar
04 Seçilen track için ölçülebilir kanıt
05 İncelenebilir lead durumu, olaylar ve sipariş sonuçları
06 Agent Testing Lab'de ölçümlü en az bir açık test çalışması

Üretim notu: Gerçek kişilere ileride yapılacak herhangi bir ulaşım, ayrı izin, yargı yetkisi ve telemarketing uyumu tasarımı gerektirir. Bu konsept hiçbir gerçek iletişim içermez ve bunu kapsam dışı bir muafiyet olarak sunmaz.
