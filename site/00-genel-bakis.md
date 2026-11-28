# Genel Bakış
URL: https://hackathon.girisimciler.co/
(Kopyalandı: 2026-11-28, built-in browser get_page_text)

GIRIŞIMCILER GLOBAL CONNECT 2027
Girişimciler Company · 15–16 Mayıs 2027 · İstanbul, Türkiye
Dünyanın dört bir yanındaki Türk girişimciler için AI satış asistanları geliştirin.

Takımlar, ABD ağırlıklı ve Avrupa'nın ikinci büyük pazar olduğu küresel bir diaspora için etkinlik bileti satan outbound agent'lar kurar: aynı etkinlik verisi, aynı sanal kanallar, aynı CRM ve 1.000 sentetik müşteri personası. Başarı, doğrulanabilir ticari sonuçla ölçülür.

[Buton: Demo turunu başlat] [Link: Lead'leri gör]

## SİMÜLASYON MİMARİSİ (Önizleme · çalışan AI yok)
- Takımın AI satış agent'ı — TAKIM GELİŞTİRİR. Satış kararı, hafıza, bilet ve CRM işlemleri. Framework, model ve mimari serbest.
- ↕ Sanal outbound oturum — REST · event · simulations/start
- AI müşteri simülatörü — ORGANİZATÖR SAĞLAR. 1.000 persona şablonundan biri. İnsan test eden, mikrofon veya telefon hattı yoktur.
- Etkinlik & bilet verisi: 4 bilet · kampanya · SSS
- Global Diaspora CRM: 24 küratörlü lead
- Envanter & quote: Hold · onay · mock sipariş
- Sanal WhatsApp: REST + event
- Sanal e-posta: Thread · reply
- Agent Testing Lab: Expected vs actual

## Küresel hedef kitle: ABD önde, Avrupa güçlü ikinci
Hedef havuz ağırlıkları ve test dağılımı. Gerçek demografik veya talep ölçümü değildir. (İLLÜSTRATİF SENTETİK ÖRNEKLEM)
- ABD %55 · Persona 550 · CRM lead 13 — New York, San Francisco, Boston, Austin, Chicago, Los Angeles, Seattle, Miami, Washington DC, Houston
- Avrupa / BK %35 · Persona 350 · CRM lead 8 — Berlin, Munich, Amsterdam, Rotterdam, London, Paris, Zurich, Stockholm, Vienna, Brussels
- Diğer %10 · Persona 100 · CRM lead 3 — Toronto, Montreal, Dubai, Abu Dhabi, Sydney, Melbourne, Singapore, Doha

Demo amaçlı örneklem ağırlığı; demografik tahmin değil. ABD'ye özel bir kapsam yoktur; Türkçe ve İngilizce karışık iletişim doğal kabul edilir.

## SANDBOX ÖZETİ · SEED V2.0 (MOCK VERİ)
- KATILIMCI TAKIM: 40 (illüstratif)
- SENTETİK PERSONA: 1.000 (550 ABD · 350 AB/BK · 100 diğer)
- CANLI AI OTURUMU: 0 (mock ortamda çalışan simülatör yok)
- CRM LEAD: 24 (küratörlü, 3 pazar)
- BİLET KAPASİTESİ: 1.000 (582 onaylı · 70 hold (mock))
- TEST SENARYOSU: 10+6 (16 toplam · açık + gizli jüri)

## Öne çıkan lead: Elif Yılmaz · New York (lead_014)
Vitrin lead'inin gerçek durumu ve takımınızın onun için yaptıkları.
Aşamalar: Yeni → İletişimde → İlgili → Nitelikli → Teklif gönderildi → Bilet onaylı (mock)
MESAJ 0 · AI↔AI OTURUM 0 · TEKLİF · HOLD · SİPARİŞ 0 · CRM AKTİVİTESİ 0
Bu sayılar takımınızın dev run'ında bu lead için kaydedilenlerdir. Agent'ınız çalıştıkça artar. Founder Pass $289 → EARLY20 $231.20.

Son olaylar — 0afb0820 · lead_014 · en yeni üstte · UTC — "Henüz olay yok. Agent'ınız bu lead için bir şey yaptığında burada görünür."
(Not: "0afb0820" muhtemelen takımın dev run / tenant kimliği.)

## Bilet envanteri
Seed başlangıç durumu · kapasite = onaylı + hold + müsait
| Bilet | Fiyat | Not | Müsait / Kapasite | tier id |
|---|---|---|---|---|
| Student Pass | $89 | onay gerekir | 64 / 120 | pass_student |
| Founder Pass | $289 | | 128 / 440 | pass_founder |
| Investor Pass | $549 | onay gerekir | 65 / 180 | pass_investor |
| Community Pass | $169 | | 91 / 260 | pass_community |

## Modüller (aynı seed, aynı lead/persona kimlikleri)
- Etkinlik & Biletler (/etkinlik): 4 bilet sınıfı, kampanya kuralları, program ve garanti edilmeyenler.
- Global Diaspora CRM (/crm): ABD, Avrupa/BK ve diğer ülkelerden 25 lead; her biri 1.000 sentetik personadan biri. İzinler, itirazlar, bilet ve bütçe uyumu. (Not: üstte 24, burada 25 yazıyor — tutarsızlık.)
- Simüle Outbound · AI↔AI (/iletisim/sesli): örnek transkript. Gerçek arama veya ses yok.
- Sanal WhatsApp (/iletisim/whatsapp): teslim durumları simüle, yanıtlar AI persona.
- Sanal E-posta (/iletisim/eposta): @example.test thread'leri, teklif e-postası, CRM'e bağlanan yanıtlar.
- Takvim & Envanter (/takvim): İstanbul programı, kontenjan, onay gerektiren matchmaking slotları.
- Agent Testing Lab (/testler): metin, AI↔AI ses önizlemesi, kanallar arası yolculuk. Örnek skorlar.
- Developer Workspace (/gelistirici): örnek API sözleşmesi, çalışmıyor. Maskelenmiş token ve event örnekleri.

Bu ekranlar bir ürün konseptidir. Arama, ses, mesaj, sipariş ve test sonuçları gerçek değildir; bu sürümde canlı AI yoktur.
