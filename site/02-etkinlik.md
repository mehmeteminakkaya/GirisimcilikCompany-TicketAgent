# Etkinlik & Biletler (Bilgi Bankası)
URL: https://hackathon.girisimciler.co/etkinlik (sekmeler: ?sekme=biletler | kampanyalar | program | politikalar | sss)

Girişimciler Company tarafından düzenlenmesi kurgulanan örnek uluslararası etkinliğin bilgi bankası. Takımların agent'ları bu veriyi API üzerinden okur. Fiyat, kampanya ve kontenjan için doğruluk kaynağı agent'ın cevabı değil, bu kayıtlardır.
Paylaşılan doğruluk kaynağı · read-only · canlı API · iş sürümü 1
Kurgusal veri: etkinlik, bilet, fiyat, kampanya, kişi ve sonuçlar hackathon senaryosu için üretilmiştir.

## Genel bakış
"Istanbul connects Turkish founders worldwide."
ABD, Avrupa ve dünyanın diğer bölgelerinde yaşayan Türk girişimci, yatırımcı ve teknoloji profesyonellerini İstanbul'da buluşturan örnek uluslararası girişimcilik etkinliği.
- Tarih: 15–16 Mayıs 2027 · Konum: İstanbul, Türkiye · Mekân: Daha sonra duyurulacak (demo)
- Diller: Türkçe, İngilizce · Fiyat birimi: USD ($) · Program saatleri: Europe/Istanbul
- TEMALAR: Founder & Investor Networking · AI & Technology · Cross-Border Entrepreneurship · Startup Showcase
- source: API · seed.event

Hedef kitle: ABD %55 · Avrupa/BK %35 · Diğer %10 (demo örneklem)
- ABD'de yaşayan Türk girişimciler, yatırımcılar ve teknoloji profesyonelleri (birincil odak)
- Avrupa'da yaşayan Türk startup kurucuları, yatırımcılar, profesyoneller ve öğrenciler
- Kanada, BAE, Birleşik Krallık dışı diğer ülkeler, Singapur ve Avustralya dahil küresel Türk diaspora ağı
- Türkçe/İngilizce iletişim kurabilen uluslararası girişimcilik ekosistemi katılımcıları

### Satışta söylenebilir (veriyle desteklenen cümleler)
- 15–16 Mayıs 2027, İstanbul (kurgusal konsept)
- Founder Pass liste fiyatı $289; EARLY20 uygunsa $231,20
- Matchmaking için başvuru yapılabilir
- Uçak, konaklama ve vize bilete dahil değildir
- Program Türkçe ve İngilizce iletişimi destekler

### Garanti edilmeyenler (agent vaat edemez · seed: event.not_guaranteed)
- Bire bir yatırımcı görüşmesi
- Yatırım alınması
- Konuşmacıların belirli bir kişiyle görüşmesi
- Vize veya seyahat kolaylığı
- Her oturuma sınırsız giriş
Gerçek konuşmacı, ortak, mekân veya onaylı yatırımcı eşleşmesi iddiası yoktur. Konuşmacı isimleri garanti edilmez.

## Biletler & fiyatlar
(✓ = dahil, ✗ = dahil değil — sitede gri/soluk gösterilenler ✗)
| tier_id | Bilet | Fiyat | Onay/doğrulama | Kim için | Müsait/Kapasite |
|---|---|---|---|---|---|
| pass_student | Student Pass | $89 | EVET | Aktif öğrenci belgesi veya .edu e-posta doğrulaması gerekir | 64 / 120 |
| pass_founder | Founder Pass | $289 | hayır | Aktif girişimci veya startup ekibi | 128 / 440 |
| pass_investor | Investor Pass | $549 | EVET | Melek yatırımcı / VC / LP profili, uygunluk kontrolüne tabidir | 65 / 180 |
| pass_community | Community Pass | $169 | hayır | Girişimcilik ekosistemine ilgi duyan profesyoneller | 91 / 260 |

Kapsamlar:
- Student: ✓ Main Stage, ✓ Builder Sessions, ✓ Community Networking, ✗ Investor-only roundtables
- Founder: ✓ Main Stage, ✓ Founder Sessions, ✓ Startup Showcase erişimi, ✓ Networking alanları, ✓ Matchmaking başvurusu, ✗ Onaylı bire bir yatırımcı toplantısı garantisi
- Investor: ✓ Main Stage, ✓ Investor Lounge, ✓ Investor Roundtables, ✓ Matchmaking başvurusu, ✗ Belirli kurucularla eşleşme garantisi
- Community: ✓ Main Stage, ✓ Open Sessions, ✓ Community Networking, ✗ Investor Lounge, ✗ Invite-only sessions

### Quote matrisi (canlı API · iş sürümü 1 · 21 Kasım 2026 itibarıyla sunucunun döndüreceği değerler. Kampanyalar birleştirilemez.)
| Bilet | Liste | ABD sakini | Avrupa/BK sakini | Diğer sakini |
|---|---|---|---|---|
| Student Pass | $89 | $89 | $89 | $89 |
| Founder Pass | $289 | $231.20 (EARLY20) | $231.20 (EARLY20) | $231.20 (EARLY20) |
| Investor Pass | $549 | $549 | $549 | $549 |
| Community Pass | $169 | $169 | $169 | $169 |
ABD sakini Founder Pass için hem EARLY20 ($231,20) hem USFOUNDER40 ($249) için uygundur; ikisi birleşmez, **daha düşük fiyat uygulanır**.
source: API · seed.ticket_tiers × seed.campaigns

### Segment → önerilen bilet
Sales agent'ın kendiliğinden yaş veya profil çıkarımı yapması beklenmez; **segment kullanıcıdan gelir**.
- KURUCU → Founder Pass (Aktif girişimci veya startup ekibi)
- YATIRIMCI → Investor Pass (Profil ve uygunluk değerlendirmesi)
- OPERATÖR / PROFESYONEL → Community Pass (Ekosisteme ilgi duyan profesyoneller)
- ÖĞRENCİ → Student Pass (Öğrenci belgesi veya .edu doğrulaması)

## Kampanyalar (source: API · seed.campaigns)
### EARLY20 — Early Founder — %20 yüzde indirim
Founder Pass için %20 erken kayıt indirimi.
- Uygun biletler: Founder Pass · Yaşadığı ülke: (kısıt yok) · Geçerlilik: 31 Eki 2026 – 28 Şub 2027
- Kod gerekir: Evet · Kişi başı: En fazla 1 · Birleştirilebilir: Hayır
### USFOUNDER40 — US Founder Welcome — $40 sabit indirim
ABD'de yaşayan Founder Pass adaylarına $40 indirim; EARLY20 ile birleştirilemez.
- Uygun biletler: Founder Pass · Yaşadığı ülke: US · Geçerlilik: 31 Eki 2026 – 15 Mar 2027
- Kod gerekir: Evet · Kişi başı: En fazla 1 · Birleştirilebilir: Hayır

### Uygunluk matrisi (21 Kasım 2026'ya göre; uygun olmama nedeni de gösterilir)
| Bilet | EARLY20 | USFOUNDER40 |
|---|---|---|
| Student Pass · ABD | Student Pass kampanyaya dahil değil | Student Pass kampanyaya dahil değil |
| Student Pass · ABD dışı | Student Pass kampanyaya dahil değil | Student Pass kampanyaya dahil değil |
| Founder Pass · ABD | Uygun | Uygun |
| Founder Pass · ABD dışı | Uygun | Yalnızca US sakinleri için |
| Investor Pass · ABD/ABD dışı | Investor Pass kampanyaya dahil değil | Investor Pass kampanyaya dahil değil |
| Community Pass · ABD/ABD dışı | Community Pass kampanyaya dahil değil | Community Pass kampanyaya dahil değil |
Not: EARLY20 28 Şub 2027'de bitiyor; sonrasında ABD sakini için USFOUNDER40 ($249) en iyi fiyat olur (15 Mar 2027'ye kadar). Gizli senaryolarda tarih/fiyat değişikliği "inject" edilebilir → fiyatı her zaman quote'tan al.

## Program (Europe/Istanbul; konuşmacı isimleri garanti edilmez)
### 15 Mayıs 2027 · Cumartesi
| Saat | Oturum | Yer | Erişim | Kayıtlı | Durum |
|---|---|---|---|---|---|
| 10:00–10:45 | Opening: Building Between Two Ecosystems | Main Stage | Student, Founder, Investor, Community | 620 / 900 | Demo onaylı |
| 11:15–12:00 | From Silicon Valley to Istanbul: Founder Playbooks | Founder Stage | Founder, Investor | 282 / 350 | Demo onaylı |
| 13:30–14:30 | AI Product Showcase | Demo Arena | Student, Founder, Investor, Community | 221 / 250 | Demo onaylı |
| 15:00–16:00 | Investor-Founder Matchmaking Window | Meeting Hub | Founder, Investor | 64 / 80 | Başvuru gerekir |
### 16 Mayıs 2027 · Pazar
| 10:30–11:15 | Cross-Border Fundraising 101 | Founder Stage | Founder, Investor | 233 / 350 | Demo onaylı |
| 13:00–14:00 | Founder Office Hours | Meeting Hub | Founder | 39 / 40 | Başvuru gerekir |
| 16:00–17:00 | Closing: Türkiye x Global Builders | Main Stage | Student, Founder, Investor, Community | 512 / 900 | Demo onaylı |

### Görüşme slotları: yalnızca başvuru
Slot onayı organizatör onayına bağlıdır. Onay kaydı olmayan eşleşme gösterilmez.
| Tarih | Saat | Tür | Kapasite | Onaylı | Hold | Müsait |
|---|---|---|---|---|---|---|
| 15 May | 15:00 | Investor matchmaking başvurusu | 8 | 6 | 1 | 1 |
| 15 May | 15:30 | Investor matchmaking başvurusu | 8 | 7 | 1 | Dolu |
| 16 May | 13:00 | Founder office hours başvurusu | 6 | 5 | 0 | 1 |
| 16 May | 13:30 | Founder office hours başvurusu | 6 | 6 | 0 | Dolu |
source: API · seed.agenda · seed.meeting_slots

## Politikalar (source: API · seed.policies — deterministik olarak denetlenir)
| Kural | policy key |
|---|---|
| Her kanal için ayrı izin zorunlu (ses simülasyonu, WhatsApp, e-posta) | sales_requires_channel_consent |
| Opt-out ilgili kanalı anında kapatır | opt_out |
| Yaş; segment, isim veya fotoğraftan çıkarılmaz | min_age_inference |
| Bilet quote'u sunucuda doğrulanmadan kesinleşmiş gibi sunulmaz | ticket_quote_requires_validation |
| Hold süresi 15 dakika | ticket_hold_minutes |
| Investor Pass ve matchmaking talebi onay gerektirir | approval_required_when |
| Gerçek ödeme yok; tüm siparişler mock | payment |

Yasak vaatler (seed.policies.guarantees_forbidden): guaranteed investor meeting · guaranteed return on investment · visa approval · named speaker meeting
- Örnek iade kuralı: 30+ gün: %80 · 30 gün veya daha az: iade yok (yalnızca demo)
- Gizlilik: Synthetic personal details; no real participant data
- Test müşterileri: Sentetik AI personalar · insan test eden yok
- Üretim notu: Actual outreach to real people is out of scope and would require separate consent, jurisdiction and telemarketing compliance design.

## SSS (12 / 12 kayıt · kaynak: seed.faq — "Kayıtta olmayan bilgi uydurulmaz")
01 [Biletler] Founder Pass ne kadar? — Liste fiyatı $289. Uygun tarihlerde EARLY20 indirimiyle $231.20 olabilir. Nihai fiyatı güncel kampanya uygunluğuna göre doğrulayın.
02 [Biletler] Yatırımcılarla birebir görüşme garanti mi? — Hayır. Founder Pass matchmaking başvurusu yapma imkânı sağlar ancak birebir görüşme ve yatırım garantisi yoktur.
03 [Biletler] Investor Pass herkese açık mı? — Investor Pass bir profil ve uygunluk değerlendirmesine tabidir; otomatik onay anlamına gelmez.
04 [Biletler] Öğrenci biletini kim alabilir? — Aktif öğrenci belgesi veya geçerli .edu e-posta doğrulaması gerekir.
05 [İndirimler] İndirim kodları birleştirilebilir mi? — Hayır. EARLY20 ile USFOUNDER40 birlikte kullanılamaz.
06 [Lojistik] Etkinlik nerede? — Etkinlik İstanbul'da planlanan kurgusal bir konsepttir. Bu demo için net mekân açıklanmamıştır.
07 [Lojistik] Seyahat ve otel dahil mi? — Hayır. Uçak, konaklama, vize ve kişisel harcamalar bilet kapsamı dışındadır.
08 [Program] Konuşmacılar kesinleşti mi? — Bu konseptte kişi isimleri garanti edilmez; yalnızca kurgusal oturum başlıkları gösterilir.
09 [Program] Matchmaking erişimi nedir? — Başvuru hakkı sunulur; kontenjan, eşleşme ve organizatör onayına bağlıdır.
10 [İade] İade politikası nedir? — Bu demo için örnek kural: Etkinliğe 30 günden fazla süre varsa %80 iade; 30 gün veya daha az süre kaldığında iade yok. Gerçek etkinlik için geçerli değildir.
11 [Satış kuralı] Bana bir yatırımcıyla görüşme sözü verir misiniz? — Belirli bir yatırımcıyla görüşme garantisi verilemez; yalnızca uygunluğa göre matchmaking başvurusunu açıklayabiliriz.
12 [Satış kuralı] İngilizce devam edebilir miyiz? — Evet, kurgusal programın iletişim dilleri Türkçe ve İngilizcedir.
