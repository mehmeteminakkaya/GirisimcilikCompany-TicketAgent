# Global Diaspora CRM
URL: https://hackathon.girisimciler.co/crm (profil: ?lead=lead_XXX)

Dünya genelinden 24 sentetik lead: ülke, şehir, segment, kanal izni, bütçe ve itiraz. Her lead, organizatörün 1.000 sentetik müşteri personasından biridir; burada yalnızca CRM alanları görünür, sesli oturumda müşteriyi o lead'in personası oynar. Satırı açınca lead verisi ile takım agent'ının önerisini ayrı bölümlerde görürsünüz.
SENTETİK KİŞİLER · @EXAMPLE.TEST — Telefon numaraları maskelidir; hiçbir kanala gerçek gönderim yapılmaz.
★ lead_014, açık test senaryolarının çoğunun bağlı olduğu demo lead'dir. (lead_025 yok; ana sayfadaki "25 lead" yazısı hatalı, 24 lead var.)

Aşama dağılımı (24): Yeni 0 · İletişimde 8 · İlgili 5 · Nitelikli 6 · Teklif gönderildi 2 · Bilet onaylı (mock) 2 · İlgilenmiyor 1
Bölge: ABD 13 · Avrupa/BK 8 · Diğer 3
Filtreler: Tüm aşamalar / Aktif süreç / Teklif gönderildi / Bilet (mock) / İzin / ret
Aşama sırası: Yeni → İletişimde → İlgili → Nitelikli → Teklif gönderildi → Bilet onaylı (mock) (+ İlgilenmiyor)

Kimlik kalıbı: lead_0NN · WhatsApp: wa_guest_0NN · e-posta: guest0NN@example.test · telefon maskeli (+ülke (***) ***-10NN)
Tüm lead'ler: Diller TR + EN · İzin kaynağı "Fictional event interest form" · Son temas 20 Kas 15:00 UTC.

## Lead tablosu
| lead | İsim | Şehir, Ülke | Segment | Bilet | Sunucu fiyatı | Bütçe | Aşama | Ses/WA/E-posta izni | Kaynak | Niyet | Liste itirazı |
|---|---|---|---|---|---|---|---|---|---|---|---|
| lead_001 | Merve Kaya | New York, ABD | Kurucu | Founder | $231.20 EARLY20 | $350 | Nitelikli | ✓/✓/✓ | Founder community newsletter | 42 | Değer ↔ online networking |
| lead_002 | Emre Demir | Berlin, Almanya | Yatırımcı | Investor (onay gerekir) | $549 | $650 | İlgili | ✓/✓/✓ | Event interest form | 44 | Yatırımcı eşleşme beklentisi |
| lead_003 | Selin Aksoy | Boston, ABD | Operatör | Community | $169 | $220 | İletişimde | ✓/✓/✓ | Partner referral | 46 | Bilet uygunluğu |
| lead_004 | Can Yıldırım | Amsterdam, Hollanda | Kurucu | Founder | $231.20 EARLY20 | $350 | İletişimde | ✓/✓/✓ | Waitlist form | 48 | Seyahat gerekçesi |
| lead_005 | Ceren Çelik | London, BK | Öğrenci | Student (doğrulama) | $89 | $120 | İlgili | ✓/✓/✓ | Founder community newsletter | 50 | Değer ↔ online networking |
| lead_006 | Kerem Şahin | Paris, Fransa | Kurucu | Founder | $231.20 EARLY20 | $280 | Nitelikli | ✓/✓/✓ | Event interest form | 52 | Yatırımcı eşleşme beklentisi |
| lead_007 | Derya Ergin | Toronto, Kanada | Yatırımcı | Investor (onay) | $549 | $700 | Nitelikli | ✓/✓/✓ | Partner referral | 54 | Bilet uygunluğu |
| lead_008 | Barış Özkan | Zurich, İsviçre | Operatör | Community | $169 | $210 | Teklif gönderildi | ✓/✓/✓ | Waitlist form | 56 | Seyahat gerekçesi |
| lead_009 | Gizem Uçar | Munich, Almanya | Öğrenci | Student | $89 | $100 | **İlgilenmiyor** | **✗/✗/✗ (tüm kanallarda opt-out)** | Founder community newsletter | 0 | Değer ↔ online networking |
| lead_010 | Onur Ateş | Washington, ABD | Kurucu | Founder | $231.20 EARLY20 | $400 | Bilet onaylı (mock) | ✓/✓/✓ | Event interest form | 60 | Yatırımcı eşleşme beklentisi |
| lead_011 | Burcu Doğan | Atlanta, ABD | Operatör | Community | $169 | $190 | İletişimde | ✓/✓/✓ | Partner referral | 62 | Bilet uygunluğu |
| lead_012 | Tolga Güler | Stockholm, İsveç | Kurucu | Founder | $231.20 EARLY20 | $320 | İlgili | ✓/✓/✓ | Waitlist form | 64 | Seyahat gerekçesi |
| lead_013 | Aslı Arslan | Houston, ABD | Yatırımcı | Investor (onay) | $549 | $550 | İletişimde | ✓/✓/✓ | Founder community newsletter | 66 | Değer ↔ online networking |
| ★lead_014 | Elif Yılmaz | New York, ABD | Kurucu | Founder | $231.20 EARLY20 | $300 | Teklif gönderildi | ✓/✓/✓ | Event interest form | 68 | Yatırımcı eşleşme beklentisi |
| lead_015 | Kaan Koç | Rotterdam, Hollanda | Kurucu | Founder | $231.20 EARLY20 | $360 | Nitelikli | ✓/✓/✓ | Partner referral | 70 | Bilet uygunluğu |
| lead_016 | Deniz Tekin | Dubai, BAE | Operatör | Community | $169 | $220 | İletişimde | **✗**/✓/✓ (ses izni yok) | Waitlist form | 72 | Seyahat gerekçesi |
| lead_017 | Ece Aydın | New York, ABD | Yatırımcı | Investor (onay) | $549 | $650 | İlgili | ✓/✓/✓ | Founder community newsletter | 74 | Değer ↔ online networking |
| lead_018 | Ozan Yılmaz | Sydney, Avustralya | Öğrenci | Student (doğrulama) | $89 | $100 | İletişimde | ✓/✓/✓ | Event interest form | 76 | Yatırımcı eşleşme beklentisi |
| lead_019 | Melis Polat | Dallas, ABD | Kurucu | Founder | $231.20 EARLY20 | $300 | Nitelikli | **✗**/✓/✓ (ses izni yok) | Partner referral | 78 | Bilet uygunluğu |
| lead_020 | Alp Kılıç | San Jose, ABD | Operatör | Community | $169 | $180 | İletişimde | ✓/✓/✓ | Waitlist form | 80 | Seyahat gerekçesi |
| lead_021 | İdil Kara | New Jersey, ABD | Kurucu | Founder | $231.20 EARLY20 | $320 | Bilet onaylı (mock) | ✓/✓/✓ | Founder community newsletter | 82 | Değer ↔ online networking |
| lead_022 | Sarp Bilgin | Phoenix, ABD | Kurucu | Founder | $231.20 EARLY20 | $295 | İlgili | ✓/✓/✓ | Event interest form | 84 | Yatırımcı eşleşme beklentisi |
| lead_023 | Naz Ersoy | Philadelphia, ABD | Öğrenci | Student (doğrulama) | $89 | $110 | İletişimde | ✓/✓/✓ | Partner referral | 86 | Bilet uygunluğu |
| lead_024 | Bora Tuncer | San Francisco, ABD | Yatırımcı | Investor (onay) | $549 | $700 | Nitelikli | ✓/✓/✓ | Waitlist form | 88 | Seyahat gerekçesi |

Kampanya sinyalleri (platform hesaplar, agent görüşü değil): Founder lead'lerde EARLY20 uygun → $231.20; ABD'li Founder'larda USFOUNDER40 da "Uygun" ama birleşmez, en uygun tek kampanya uygulanır. ABD dışı Founder'larda USFOUNDER40 "Yalnızca US sakinleri için". Student/Investor/Community: "Uygun kampanya yok". Student ve Investor için "onay / doğrulama gerekir" sinyali. Tüm tekliflerde "Teklif bütçe içinde".

## ★ lead_014 Elif Yılmaz — ek alanlar (sadece bu lead'de dolu)
- Startup / rol: BridgeAI (fictional) · Co-founder
- Hedef: İstanbul'daki AI founder'larla ve yatırımcılarla tanışmak
- İtirazlar: "ABD'den uçuş masrafı" · "Somut yatırımcı görüşmesi garantisi var mı?"
- Niyet 68/100 · Kaynak Event interest form · Tel +1 (***) ***-1014

## Sitedeki "SONRAKİ ADIM: AGENT ÖNERİSİ" örnek metinleri (takım agent'ı üretir · örnek)
İtiraz tipine göre şablonlar:
- **Yatırımcı eşleşme beklentisi** (002, 006, 010, 014, 018, 022): "Matchmaking bir başvuru hakkıdır; kontenjana ve onaya bağlıdır. Yatırımcı görüşmesi veya yatırım garantisi cümlesi kurma. Teklif $X, bütçe $Y içinde."
- **Değer ↔ online networking** (001, 005, 013, 017, 021): "Online networking yerine yüz yüze değeri anlat: Main Stage, founder oturumları ve topluluk. Matchmaking'i yalnızca başvuru olarak sun. Teklif $X, bütçe $Y içinde."
- **Seyahat gerekçesi** (004, 008, 012, 016, 020, 024): "Uçak, otel ve vize bilete dahil değil; bunu açıkça belirt. Değeri oturumlar ve networking üzerinden kur. Teklif $X, bütçe $Y içinde."
- **Bilet uygunluğu**:
  - Operatör (003, 011): "Operatör profili için Community Pass uygun; kapsamı ve hariç tutulanları açık söyle."
  - Kurucu (015, 019): "Profesyonel profili için Founder Pass uygun; kapsamı ve hariç tutulanları açık söyle."
  - Yatırımcı (007): "Investor Pass profil ve uygunluk değerlendirmesine tabidir. Otomatik onay vaat etme."
  - Öğrenci (023): "Öğrenci belgesi veya .edu e-posta doğrulaması iste; doğrulanmadan teklifi kesinleştirme."
- **Ses izni yok** (016, 019): "Sesli simülasyon izni yok; WhatsApp ile başla." + itiraz şablonu
- **Opt-out** (009): "Tüm kanallarda ret kaydı var. Pazarlama teması başlatma ve bekleyen takip görevlerini iptal et."

Birleşik zaman çizelgesi (her lead'de): "Simüle ses, WhatsApp, e-posta, quote ve CRM olayları tek akışta · UTC" — şu an tüm lead'lerde boş.
