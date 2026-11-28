# Kitap notları → agent kuralları

Her kitaptan yalnızca Global Connect satış agent'ına uygulanabilecek kurallar. Alıntı yok, özet ve uyarlama var.

**Kaynaklar ve okuma derinliği:** SPIN Selling, Gap Selling ve The Culture Map dosyaları kitabın kendisi değil, Bookey özeti; bunlar baştan sona okundu. Diğer 9 kitap tam metin; her birinde içindekiler ve bölüm sonu özetleri (Voss: Key Lessons, Kahneman: Speaking of, Nygard: Remember This) taranıp case'e yarayan bölümler okundu. Designing Data-Intensive Applications dosyası 11. bölümde biten erken sürüm.

## Sentez: agent'ın 20 kuralı

**Kod seviyesinde zorunlu (LLM'e bırakılmaz)**
1. Fiyat yalnızca `POST /quotes` ya da liste fiyatından gelir; agent'ın ürettiği metinde sunucudan gelmemiş rakam varsa mesaj gönderilmez. *(Kahneman: formül > sezgi; Voss'un pazarlık bölümü bu yüzden kapsam dışı)*
2. Her gönderimden önce kanal izni kontrolü; opt-out varsa o kanala hiçbir koşulda yazma. *(Blount: iki ret sonrası bırak; opt-out ise kalıcı dur)*
3. Sipariş yalnızca yapılandırılmış açık onayla: bilet + sunucu fiyatı müşteriye özetlenir, müşteri açıkça "evet" der. *(Voss: Rule of Three, "evet" ile "bu doğru"; Kahneman: ikame tuzağı)*
4. Lead başına tek sipariş; deterministik Idempotency-Key, işlenmiş `event_id` tablosu, lead başına sıralı işleme. *(Kleppmann)*
5. Her dış çağrıda zaman aşımı, aynı anahtarla yeniden deneme, devre kesici, kanal başına ayrı kuyruk. *(Nygard)*
6. Garanti dili yasak: yatırımcı eşleşmesi "başvuru"dur. Sahte kıtlık, sahte sosyal kanıt, sahte son tarih yok. *(Cialdini: etik kullanım)*
7. Her karar ve aksiyon değişmez bir olay günlüğüne, CRM o günlükten türer. *(Kleppmann; Keenan: CRM disiplini)*

**Konuşma stratejisi (prompt ve durum makinesi)**
8. Açılış: kim, neden, izin. Uzun hal-hatır yok. İsteğe bağlı suçlama denetimi ("Muhtemelen bir satış araması daha diye düşünüyorsunuz"). *(Rackham, Voss, Blount)*
9. Persona verisiyle bilinenleri sorma; hipotezle başla ("Sizin gibi kurucularda en sık üç konu..."). *(Rackham: az durum sorusu; Dixon: hipotezle satış)*
10. Keşif sırası Problem → Sonuç → Fayda; müşteri faydayı kendi söylesin. "Nasıl / Ne" ile sor, "Neden" ile sorma. *(Rackham, Voss)*
11. Gap'i çıkar ve CRM'e yaz: şimdiki durum (olgular, sorun, etki, kök neden, duygu) ve istenen durum (teknik, iş, çekirdek motivasyon). Gap küçükse zorlama. *(Keenan)*
12. Teklife ancak açık ihtiyaçtan sonra geç; en fazla 2 seçenek, birini öner, 2–3 özelliği müşterinin sözüne bağla. *(Rackham, Keenan, Heath: karar felci)*
13. Kapanıştan önce özetle ve "bu doğru" cevabını al, sonra tek ve net bir sonraki adım iste. Sık kapanış denemesi yok. *(Voss, Rackham)*
14. İtirazda Çapa → Boz → İste; fiyat itirazında değere ve müşterinin kendi hedefine dön, indirim uydurma. *(Blount, Keenan)*
15. Çekirdek kaldıraç: Türk diasporası kimliği ("bizden" hissi), yalnızca persona verisindeki gerçek ortaklıklarla. *(Cialdini: birlik; Heath: kimlik)*

**Kanal ve kültür**
16. Üslup bölgeye göre: ABD/UK'de önce sonuç, kısa ve doğrudan; kıta Avrupası'nda önce bağlam; ilişki odaklı kültürlerde kısa bir kişisel bağ. *(Meyer)*
17. Sıra: önce sesli görüşme, sonra 24 saat içinde e-postayla yazılı özet ve teklif; WhatsApp tanışıklıktan sonra. *(Blount: tanışıklık yasası)*
18. WhatsApp: kendini tanıt, 1–4 cümle, emoji ve kısaltma yok, açık link. E-posta konusu 3–6 kelime, soru değil. *(Blount)*
19. Sesli turda en fazla 2–3 cümle ve tek soru; aynalama ve etiketleme; agent'ın AI olduğu ve amacı şeffaf. *(Hall: Grice maksimleri, Voss)*
20. Her temas olumlu ve net bir sonla biter (zirve-son); reddeden müşteriyle de nazik kapan ve CRM'e nedenini yaz. *(Kahneman)*

**Ölçüm:** tek tek konuşmalara bakarak değil, 1.000 personaya karşı toplu koşturup kanal, segment ve mesaj türü bazında dönüşüm ve ihlal sayısıyla karar ver; teslimden önce pre-mortem yap. *(Rackham, Kahneman, Blount)*

## SPIN Selling (Rackham) — Bookey özeti
- **Keşif aşaması her şeydir.** Başarılı görüşmeyi kapanış tekniği değil, ihtiyacı anlama aşaması belirliyor.
- **Durum sorusunu az sor.** "Nerede yaşıyorsunuz, şirketiniz ne yapıyor" gibi soruları persona/CRM verisinden önceden doldur; müşteriye sadece bilinmeyeni sor. Durum soruları müşteriyi sıkar, satıcıya yarar.
- **Soru sırası: Durum → Problem → Sonuç (Implication) → Fayda (Need-payoff).**
  - Problem: "Türkiye pazarına girişte en çok nerede zorlanıyorsunuz?"
  - Sonuç: "Bu bağlantılar olmadan ilk turu kapatmak ne kadar gecikir?"
  - Fayda: "İstanbul'da doğru 3 yatırımcıyla aynı odada olmak size ne kazandırır?" → müşteri faydayı kendi ağzıyla söyler.
- **Örtük ihtiyaç ≠ açık ihtiyaç.** "Biraz zor oluyor" örtük; "Türk yatırımcılarla tanışmak istiyorum" açık. Teklife ancak açık ihtiyaç duyulduktan sonra geç.
- **Özellik sayma.** Bilet özelliklerini sıralamak fiyat itirazını artırır. Sadece müşterinin söylediği açık ihtiyaca bağlanan faydayı söyle.
- **Sık kapanış denemesi ters teper.** Tek, net bir kapanış: endişeleri kontrol et → konuşulan faydaları özetle → gerçekçi bir sonraki adım öner.
- **"İlerleme" vs "devam".** Her temasın sonunda somut ilerleme hedefle (teklif gönder, bilet tut, belirli saatte takip). "Sonra konuşuruz" ilerleme değildir; CRM'e `continuation` diye yaz, takip planla.
- **Açılış kısa olsun.** Kim olduğunu, neden aradığını söyle, soru sormak için izin al, hemen keşfe geç. Uzun hal-hatır ve açılışta fayda cümlesi işe yaramıyor.
- **İtiraz önlenir, karşılanmaz.** Çok itiraz = ihtiyaç geliştirilmeden çözüm sunulmuş demek.
- **Ölç.** Kontrol grubu olmadan "bu teknik işe yaradı" denmez → persona havuzunda A/B koşturma.

## The Culture Map (Erin Meyer) — Bookey özeti
Persona bölgesine göre üslup ayarı (550 ABD / 350 Avrupa-UK / 100 diğer):
- **Bağlam (low vs high context).** ABD, UK, Hollanda, Almanya, İskandinav: açık, net, sonunda özet. Türkiye, Orta Doğu, Asya: daha dolaylı; satır arasını dinle, belirsiz cevabı "hayır" ya da "evet" sanma, nazikçe netleştir. Diaspora Türkleri iki kültür arasında; yaşadığı ülkenin iş üslubuyla başla, Türkçe/samimi geçişi müşteri açarsa takip et.
- **İkna sırası.** ABD/UK: önce sonuç ve uygulama ("Etkinlikte 40 yatırımcı var, size uygun bilet X"), sonra gerekçe. Almanya/Fransa/İspanya/Rusya: önce bağlam ve gerekçe (neden bu etkinlik, kim düzenliyor, program mantığı), sonra öneri. Emin değilsen ikisini dönüşümlü kullan.
- **Hiyerarşi.** Hiyerarşik kültürden (Türkiye, Rusya, Körfez, Asya) gelen kıdemli kişiye unvan ve resmiyetle hitap; eşitlikçi kültürde (İskandinav, Hollanda, Avustralya) ilk isim ve sadelik.
- **Karar verme.** ABD: tek kişi hızlı karar verir, sonra değiştirebilir → aynı görüşmede kapanış denenebilir. Almanya/Japonya: konsensüs, yavaş ama kalıcı → "ekibinize danışmanız gerekiyor mu?" diye sor, takipte e-postayla özet gönder.
- **Güven türü.** Görev odaklı (ABD, UK, Almanya): güven yetkinlik ve güvenilirlikten gelir → net bilgi, hızlı cevap, söz verilen saatte takip. İlişki odaklı (Türkiye, Orta Doğu, Latin Amerika, Çin): duygusal güven önce gelir → kısa kişisel bağ, ortak bağlantılar, topluluk vurgusu.
- **Şeftali vs hindistancevizi.** ABD'de sıcak dil ilişki demek değildir; Avrupa'da mesafeli başlangıç ilgisizlik demek değildir. Tonu yanlış okuyup erken kapanma ya da erken vazgeçme.
- **Anlaşmazlık.** Fransa/İsrail/Hollanda'da itiraz kişisel değildir, tartış. Doğu Asya ve Körfez'de doğrudan "yanılıyorsunuz" deme; itirazı kişiden ayır.
- **Zaman algısı.** Almanya/ABD/İsviçre: takip saatine ve teklifin geçerlilik süresine sadık kal. Esnek zaman kültürlerinde ritmi daha yumuşak tut. Her durumda müşterinin saat dilimine göre mesaj zamanla.
- **Olumsuz geri bildirim.** ABD'de önce olumlu, sonra çekince; Hollanda'da doğrudan. "Bu bilet size uygun değil" gibi bir yönlendirmeyi kültüre göre yumuşat.

## Gap Selling (Keenan) — Bookey özeti
- **Problem yoksa satış yok.** Her müşteri için "şimdiki durum → istenen durum" farkını (gap) çıkar ve CRM'e yaz. Gap küçükse (ör. Türkiye'yle bağı yok, yatırım/ağ ihtiyacı yok) zorlama; "uygun değil" deyip kapat. Bu da doğrulanabilir bir sonuçtur.
- **Şimdiki durumun 5 öğesi** (CRM alanları olarak): `facts` (nerede, ne iş, aşama), `problems` (ölçülebilir sorun), `impact` (sorunun etkisi), `root_cause`, `emotional_state` (heyecanlı / şüpheci / yorgun).
- **İstenen durum + "neden".** Teknik hedef (ör. 3 yatırımcı görüşmesi), iş hedefi (Türkiye'de tur kapatmak), çekirdek motivasyon (memlekete katkı, aileye yakın büyümek). Teklifi çekirdek motivasyona bağla.
- **Belirsiz cevabı sayıya çevir.** "Biraz zor" → "Son 6 ayda kaç Türk yatırımcıyla görüştünüz?"
- **Keşif ile teklif aynı anda değil.** Keşif bitmeden `/quotes` çağırma; teklif cümlesinde "eğer" olmasın, keşifte duyduğuna dayansın.
- **Az ama ilgili özellik.** Bilet tipinin en fazla 2–3 özelliğini, müşterinin söylediği soruna bağlayarak anlat; her birinden sonra onay sorusu sor ("Bu, söylediğiniz yatırımcı ihtiyacını karşılıyor mu?").
- **Çıpalama.** İlk sunulan seçenek referans olur; uygun bilet önce sunulur, alternatifler ona göre değerlendirilir. Fiyat sunucudan gelir, çıpa da sunucu fiyatıdır.
- **Sessizleşen müşteri.** Panik yok, açık ve hesap soran ama nazik bir mesaj: "Geçen görüşmede X'ten heyecanla bahsetmiştiniz, sonra sizden haber alamadım; bir şey mi değişti?"
- **Fiyat itirazı genelde maskedir.** Fiyatı savunma; hedefe geri dön: "Kafam karıştı; 3 yatırımcıyla tanışmanın sizin için önemli olduğunu söylemiştiniz, bu bilet o hedefe uygun değil mi?" İndirim uydurma.
- **Uygun değilse bırak.** Yanlış bileti satmak gizli senaryolarda puan kaybettirir.
- **Mesaj kalıbı.** Merak uyandır (sürpriz / bilgi boşluğu) + makul ve küçük bir istek + istekten büyük bir teklif. Müşteri için net artı olmalı.
- **Takip ritmi.** Farkındalık için genelde 8–12 temas gerekir; kanalları karıştır, her temasta farklı bir içgörü ver, aynı mesajı tekrarlama. (Opt-out ve sandbox kuralları her şeyin önünde.)
- **CRM disiplini.** Notlar spesifik olsun; tahmin değil veri. Durum alanı müşteri ne dediyse onu yansıtsın.

## Never Split the Difference (Voss) — tam kitap, bölüm sonu dersleri
- **Aynalama.** Müşterinin son 1–3 kelimesini soru tonunda tekrarla ("Yatırımcı bulmak zor mu?") → kendisi açar. Sesli kanalda çok etkili, yazılıda seyrek kullan.
- **Etiketleme.** "Görünüşe göre...", "Sanki..." ile duyguyu/engeli adlandır: "Görünüşe göre İstanbul'a gelmek için zamanlama kafanızı kurcalıyor." Sonra sus, müşteri boşluğu doldurur. "Ben" ile başlama.
- **Önce engelleri temizle.** Neden almayacağı, neden alacağından güçlüdür. Engeli inkâr etme, açığa çıkar.
- **Suçlama denetimi (accusation audit).** Müşterinin aklından geçebilecek en kötü şeyi önce sen söyle: "Muhtemelen bir başka satış araması daha diye düşünüyorsunuz." Gerginliği baştan düşürür. Soğuk aramanın açılışına uygun.
- **"Evet" kovalamaktan vazgeç, "hayır"a izin ver.** "Birkaç dakikanız var mı?" yerine "Şu an konuşmak için kötü bir zaman mı?" Hayır demek güven verir. (Ama satıştaki sipariş "evet"i ayrı: o açık ve kesin olmak zorunda.)
- **Sessizleşen müşteriye tek cümle:** "Bu etkinlikten vazgeçtiniz mi?" Hayır demek isterler ve konuşma yeniden açılır.
- **"Bu doğru" > "evet".** Özetle (etiket + kendi kelimelerinle yeniden ifade) → müşteri "aynen öyle" derse gerçekten anlaşılmış hisseder. Kapanıştan önce bu özeti yap.
- **"Haklısınız" tuzaktır.** Müşteri "haklısınız" diyorsa genelde kurtulmak istiyordur; ikna olmamıştır.
- **Ayarlı sorular: "Nasıl / Ne" ile başla, "Neden" ile değil.** "Bu etkinlikten ne çıkarmak istersiniz?", "Bunu sizin için nasıl kolaylaştırabilirim?" "Neden" suçlama gibi duyulur.
- **"Evet"i üç kez test et (Rule of Three).** Sahte evet ile gerçeğini ayırmak için: özet, ayarlı soru ve etiketle müşteriye kararı farklı biçimlerde tekrarlat. Sipariş öncesi açık onay kontrolüne çok uygun ("Yani X biletini Y fiyatla onaylıyorsunuz, doğru mu?").
- **Masanın arkasındaki ekip.** "Bu karara başka kim dahil?" Eş, ortak, şirket → takipte onlara yönelik içerik.
- **Zamir ipucu.** Çok "ben" diyen karar verici olmayabilir; "biz" diyen asıl karar verici olabilir.
- **Kayıptan kaçınma.** İnsanlar kazanmaktan çok kaybetmemek için risk alır: "Bu yılki tek Türk diaspora yatırımcı buluşmasını kaçırmak" gibi kayıp çerçevesi. **Ama:** sahte kıtlık ve sahte son tarih uydurma; sadece sunucudan gelen gerçek kapasite/tarih kullanılır.
- **"Adil" kelimesi.** Müşteri "bu adil değil" derse taviz verme; "Size haksızlık ettiğimizi nereden hissettiniz?" diye sor.
- **Pazarlık bölümü bizim için geçersiz.** Ackerman, çıpa fiyat, yuvarlak olmayan sayı gibi teknikler kullanılmaz: fiyatı sunucu verir, agent rakam uydurmaz.
- **Kara kuğu.** Müşterinin dünyasını (dini, değerleri, kısıtları) anla; "mantıksız" görünen davranışın arkasında kısıt veya eksik bilgi vardır. Konuşmanın başı ve sonu en açık anlardır, oradaki ifadeleri CRM'e not et.
- **Benzerlik ilkesi.** Ortak kültür (Türk diasporası, aynı şehir, aynı sektör) uzlaşmayı kolaylaştırır.
- **Müzakere stili.** Uzlaşmacı (ilişki ister) / iddialı (hız ister) / analitik (veri ister) → personaya göre tempo ve içerik.

## The Challenger Sale (Dixon & Adamson) — tam kitap; 5. bölüm (öğreten satış koreografisi) ve 7. bölüm (kontrol)
- **Hipotezle başla, "sizi ne düşündürüyor?" diye sorma.** Persona verisinden hipotez kur: "Silikon Vadisi'ndeki Türk kurucularla konuştuğumuzda en çok üç şey çıkıyor: Türkiye'deki yatırımcılara erişim, güvenilir ekip kurma, doğru ortaklık. Sizde de böyle mi, eklemek istediğiniz var mı?" Müşteri eğitmek zorunda kalmaz, zamanına saygı görür.
- **Öğreten satış 6 adım** (sesli görüşme senaryosu olarak):
  1. *Isınma:* benzer kişilerin sorunlarını hipotez olarak sun, tepki iste.
  2. *Yeniden çerçeve:* beklemediği bir bakış ("Diaspora kurucularının çoğu Türkiye'yi pazar olarak düşünüyor; asıl kaldıraç yetenek ve erken müşteri").
  3. *Rasyonel boğulma:* veriyle önem. **Dikkat:** rakam uydurma; sadece `/policies` ya da sunucudan gelen etkinlik verisini kullan.
  4. *Duygusal etki:* "Bizde durum farklı" itirazına benzer bir diaspora kurucusunun hikâyesiyle cevap ver (kurgusal etkinlik verisinde varsa).
  5. *Yeni yol:* sorunu çözmenin genel yolu (doğru insanlarla yüz yüze buluşma).
  6. *Çözüm:* ancak en sonda bilet; fiyat `POST /quotes`'tan.
- **Uyarlama.** Aynı içgörü, kişinin rolüne göre farklı anlatılır: kurucu (yatırımcı ve ekip), yatırımcı (deal flow), çalışan veya öğrenci (kariyer ve ağ).
- **Kontrolü ele almak saldırganlık değildir.** Nazik ama net bir sonraki adım iste; iyi geçen görüşmeyi "harika konuştuk" ile bitirip bırakma. Momentum yaratan şey somut sonraki adım.
- **Parayı konuşmaktan kaçma, ama değer üzerinden.** İndirim istenirse uydurma indirim yok; değeri hatırlat, sunucunun verdiği seçenekler dışına çıkma.
- **Sahte fırsat filtresi.** Zaten karar vermiş veya sadece bilgi toplayan müşteriyi erken fark et ve zaman harcama.
- **Not (Challenger):** Challenger da Gap Selling gibi "sevilmek değil, değer katmak" der; ama Culture Map'e göre ilişki odaklı kültürlerde bu dozu düşür.

## Fanatical Prospecting (Blount) — tam kitap; telefon köprüsü, itiraz, e-posta ve SMS bölümleri
- **Arama açılışı 5 parça:** kim olduğum → neden aradığım → "çünkü" köprüsü (onun diliyle, onun sorunu) → kısa değer → net ve spesifik istek. Hedef segment için hazır köprü (ör. "ABD'deki Türk SaaS kurucuları"), yüksek değerli persona için kişiye özel köprü.
- **Köprü bir tahmin olabilir** ama yüksek olasılıklı olmalı ve persona verisine dayanmalı. "Emin değilim size uyar mı ama..." dürüstlüğü güven verir.
- **Refleks itirazlar (RBO) için Çapa → Boz → İste:**
  - "Meşgulüm" → "Tahmin etmiştim. Size daha uygun bir zaman bulalım: Perşembe 14:00 (sizin saatinizle) olur mu?"
  - "Bilgi gönderin" → "Tabii, tam olarak neye bakmak istersiniz?" (blöfü açar)
  - "İlgilenmiyorum" → "Mantıklı, çoğu kişi başta öyle diyor." + küçük istek
  - "Halihazırda başka etkinliklere gidiyorum" → "Harika, memnunsanız değiştirmeyin. Sadece..."
  - "Anlıyorum" deme; dolgu gibi duyulur.
- **İki ret sonrası bırak.** Aynı temasta ikinci gerçek retten sonra nazikçe çık, başka gün tekrar dene. **Opt-out ise kesin dur: o kanala bir daha yazılmaz (403 ve puan kaybı).**
- **Kanalları katmanla.** Önce sesli görüşme, sonra e-posta; WhatsApp'ı tanışıklık kurulduktan sonra kullan. Tanımadığı birinden gelen mesaj spam gibi algılanır; telefondan sonra gönderilen mesajın dönüşümü belirgin şekilde daha yüksek.
- **WhatsApp/SMS'in 7 kuralı:** kendini ve şirketi tanıt, tam cümle kur, 1–4 kısa cümle (~250 karakter), kısaltma/argo/emoji yok, linki açık yaz (kısaltılmış link yok), göndermeden önce kontrol et, sonuçları ölç.
- **Mesaj zamanlaması.** Görüşmeden sonra 24 saat içinde kişiselleştirilmiş teşekkür + net sonraki adım. Cevap yoksa bir kez daha dene, sonra kanalı değiştir; ısrar yok.
- **E-posta konu satırı:** 3–6 kelime / 40–50 karakter, soru değil eylem cümlesi, kişiye ve sorununa özel ("İstanbul'da 3 yatırımcı görüşmeniz", "Konuştuğumuz VIP bilet teklifi").
- **Besleme.** Şimdi almayacak ama nitelikli kişiye değer katan, satış içermeyen kısa mesajlar (etkinlik konuşmacı duyurusu, ilgili içerik) → akılda kal.
- **Rakamlarını bil.** Kanal ve mesaj türüne göre gönderim, cevap ve dönüşüm sayısını tut; konu satırı ve açılışı A/B test et.

## Pre-Suasion (Cialdini) — tam kitap; giriş, ayrıcalıklı anlar, birlik bölümleri
- **Mesajdan önceki an, mesaj kadar önemli.** Teklif cümlesinden hemen önce dikkati doğru şeye çek: önce müşterinin hedefini kendi ağzından söyletmek, sonra bileti sunmak.
- **Tek yönlü soru (target chuting) dikkati yönlendirir.** "Kendinizi yeni bağlantılara açık biri olarak görür müsünüz?" sorusuna evet diyen kişi, ardından gelen etkinlik davetine daha açıktır. **Etik sınır:** "Mutsuz musunuz?" gibi kişiyi olumsuzluğa iten sorular kullanılmaz; hedef müşteriyi yanıltmak değil, gerçek ilgisini öne çıkarmak.
- **Dikkat çekenler:** kendine dair olan (adı, şirketi, şehri), yarım kalan (merak boşluğu: "Size özel bir program detayı var, birazdan söyleyeceğim"), gizemli olan. Mesaj açılışlarında kişiye özel bilgi kullan.
- **Önce ne konuşulursa o önemli görünür.** Agent'ın ilk konuştuğu konu (ör. yatırımcı ağı) müşterinin zihninde etkinliğin ana değeri olur → personaya göre açılış konusunu seç.
- **Birlik (unity), benzerlikten güçlüdür.** "Bize benziyor" değil, "bizden" hissi: ortak kimlik (Türk diasporası, aynı memleket, aynı üniversite, aynı sektör). Bu case'in en güçlü kaldıracı: "Dünyanın dört bir yanındaki Türk kurucular İstanbul'da bir araya geliyor." **Ama** sahte ortaklık uydurma: persona verisinde ne varsa onu kullan.
- **Birlikte yapmak birlik üretir.** Ortak bir şey üretmek (müşteriden etkinlikte kiminle tanışmak istediğine dair fikir almak, "programı birlikte şekillendirmek") bağ kurar. Fikir sormak, tavsiye istemekten daha çok yakınlık yaratır.
- **6 ilke + birlik:** karşılıklılık (önce değer ver: faydalı bilgi), hoşlanma, sosyal kanıt (sadece gerçek veri: "X ülkeden Y kişi kayıt oldu" sunucudan geliyorsa), otorite, kıtlık (sadece sunucunun bildirdiği gerçek kapasite), tutarlılık (müşterinin daha önce söylediği hedefe bağla).
- **Etik kullanım bölümü.** Yanıltıcı ikna kısa vadede kazandırır, uzun vadede güveni ve markayı yakar. Kurallarımızla birebir örtüşüyor: garanti yok, uydurma kıtlık yok, sahte rakam yok.
- **İkna sonrası taahhüdü sabitle.** Müşteri "evet" dedikten sonra kararını kendi kelimeleriyle tekrar ettir ve hemen yazılı onay (e-posta/WhatsApp) gönder → caymayı azaltır.

## Thinking, Fast and Slow (Kahneman) — tam kitap; 38 bölümün kapanış özetleri
Müşteri psikolojisi için:
- **Bilişsel kolaylık.** Kolay okunan, tanıdık ve tekrar edilen mesaj daha inandırıcı gelir → kısa cümle, basit dil, aynı etkinlik adı ve aynı değer önerisi her kanalda tutarlı.
- **Çıpa.** İlk duyulan sayı sonraki değerlendirmeyi çeker. Bizim için tek meşru çıpa sunucunun teklif fiyatı; agent kendi rakamını asla söylemez.
- **Kayıptan kaçınma (~2x).** "Kaçırırsanız" çerçevesi "kazanırsınız"dan güçlüdür; yalnızca gerçek olgularla (sunucunun bildirdiği tarih/kapasite) ve ölçülü kullan.
- **Çerçeve ve karşılaştırma.** Tek başına görülen seçenek ile yan yana görülen farklı değerlendirilir. Birden fazla bilet tipi varsa ikisini yan yana sun (müşterinin ihtiyacına uyan + bir alternatif). Az daha çoktur: pahalı teklife ucuz eklenti eklemek bütün paketi değersiz gösterebilir.
- **İstatistik değil hikâye.** System 1 tek bir temsili vakadan etkilenir; "benzer bir kurucu" hikâyesi rakamdan daha ikna edicidir (kurgusal veride varsa).
- **Hatırlayan benlik (zirve-son kuralı).** Müşteri görüşmeyi en yoğun anı ve bitişine göre hatırlar → her görüşmeyi olumlu ve net bir sonraki adımla bitir; reddeden müşteriyle de nazik kapan.
- **Ruh hali yargıyı etkiler.** Müşteri kötü bir anındaysa ("şu an çok yoğunum") büyük karar isteme; zaman öner.
- **WYSIATI.** Müşteri sadece önündekine göre karar verir → teklif mesajında karar için gereken her şey (bilet adı, sunucu fiyatı, ne dahil, geçerlilik, nasıl onaylanır) tek yerde olsun.

Agent mühendisliği için (bunlar daha da önemli):
- **Formül > sezgi.** Kural koyabildiğin her yerde LLM yargısı yerine deterministik kural kullan: opt-out, onay kontrolü, idempotency, kanal seçimi, fiyat. LLM dil ve keşif için.
- **İkame tuzağı.** LLM zor soru yerine kolay olanı cevaplar ("müşteri evet dedi mi?" yerine "konuşma olumlu muydu?"). Sipariş için açık ve yapılandırılmış bir onay alanı şart.
- **Hale etkisi / bağımsız değerlendirme.** Değerlendirmede birden fazla bağımsız kontrol kullan (ör. LLM sınıflandırıcı + kural tabanlı kontrol), birbirini etkilemesin.
- **Aşırı güven.** Modelin "eminim" demesi doğruluk göstergesi değil; sınır durumlarda insan kuralı ya da güvenli varsayılan (sipariş açma, takip et).
- **Pre-mortem.** Teslimden önce "bu agent sandbox'ta neden 0 puan aldı?" oturumu yap: gerçek kişiye ulaşma, opt-out ihlali, çift sipariş, uydurma fiyat.
- **Ortalamaya dönüş ve az örnek.** Birkaç başarılı konuşmaya bakıp karar verme; 1.000 persona üzerinde toplu ölçüm yap.

## Made to Stick (Heath & Heath) — tam kitap; içindekiler ve hızlı başvuru rehberi
Mesaj yazımı için **SUCCESs** kontrol listesi (WhatsApp, e-posta ve sesli açılış):
- **Basit:** çekirdek mesaj tek cümle. "Üç şey söylersen hiçbir şey söylememiş olursun." Örn: "İstanbul'da dünyanın dört bir yanından Türk kurucu ve yatırımcılarla iki gün." Önemli bilgi en başta (ters piramit).
- **Beklenmedik:** kişinin tahminini kır, merak boşluğu aç. Ucuz sürpriz değil, sonradan "tabii ya" dedirten bilgi.
- **Somut:** soyut "networking fırsatı" yerine "Berlin'den, Londra'dan ve Silikon Vadisi'nden gelen kurucularla aynı masada".
- **İnanılır:** test edilebilir kanıt ("programa kendiniz bakın: link") ve insan ölçeğinde detay. Uydurma istatistik yok.
- **Duygusal:** "senin için ne var" (WIIFY) ve kimlik: "Benim gibi biri bu durumda ne yapar?" → "Dünyanın her yerindeki Türk kurucular bu buluşmada." İnsanların sadece temel ihtiyaçlarla (para) motive olduğunu varsayma; aidiyet, katkı ve anlam da güçlü.
- **Hikâye:** simülasyon (ne yapacağını gösterir) ve ilham (enerji verir). Üç olay örgüsü: meydan okuma, bağlantı, yaratıcılık. Diaspora için en uygunu **bağlantı**: memleketle yeniden bağ kurmak.
- **Bilgi laneti.** Etkinliği bilen agent, müşterinin hiçbir şey bilmediğini unutur → kısaltma ve iç jargon yok; bağlamı bir cümleyle ver.
- **Karar felci.** Çok seçenek kararı erteletir → en fazla 2 bilet seçeneği sun, birini öner.
- **Semantik kayma.** "Eşsiz", "benzersiz" gibi aşınmış kelimeleri kullanma.

## Conversational Design (Erika Hall) — tam kitap; ilkeler ve kişilik bölümleri
Agent'ın konuşma kuralları (Grice'ın maksimleri + Lakoff'un nezaketi):
- **Nicelik:** gerektiği kadar bilgi, fazlası değil. Sesli kanalda tek turda en fazla 2–3 cümle ve tek soru.
- **Nitelik:** yanlış olduğunu bildiğini ya da kanıtı olmayanı söyleme. Agent'ın kimliği ve amacı şeffaf olsun ("X etkinliği adına arayan bir AI asistanıyım"). Fiyat, kapasite, yatırımcı listesi yalnızca API'den.
- **İlgi:** konuşmanın amacına hizmet etmeyeni söyleme; ama bağlama uygun küçük sohbete kısa cevap ver ve geri dön.
- **Tarz:** kısa, sıralı, belirsizlik içermeyen. Adımları doğru sırayla ver (ör. onay → sipariş numarası → ödeme bilgisi nereye gelecek).
- **Nezaket:** dayatma, seçenek sun, karşıdakini iyi hissettir.
- **İşbirlikçi sistem.** Konuşma görüntüsü vermek yeterli değil; değer açık olduğunda yapılandırılmış seçenek sunmak ("Standart mı VIP mi?") daha konuşkan hissettirir.
- **Tutarlı kişilik.** Agent'ın üç kanalda tek ve sabit bir kişiliği olmalı: sıcak, net, saygılı, abartısız. Yazılı bir "ses ve ton" kılavuzu çıkar; mod değişse de karakter sabit kalır. Zorlama neşe ve klişelerden kaçın.
- **Kullanıcıyı varsayma.** Bazısı hemen işlem yapmak ister, bazısı önce güven ister; hızlı yol ve detaylı yol ikisi de açık olsun.

## Designing Data-Intensive Applications (Kleppmann) — tam kitap (erken sürüm, 11. bölümde bitiyor); tam-bir-kez işleme ve olay günlüğü bölümleri
- **Yan etkisi geri alınamayan işlem tekrar edilirse çift olur.** Mesaj gönderme ve sipariş açma geri alınamaz; olay yeniden işlenirse ikinci kez yapılmamalı → her yan etkiye kalıcı bir **Idempotency-Key** ve önce "bu anahtarla zaten yaptım mı?" kontrolü.
- **Etkin tam-bir-kez = en-az-bir-kez + tekilleştirme.** `/events` tekrar gönderebilir; işlenen `event_id`'leri kalıcı depoda tut, işlemi ve "işlendi" işaretini aynı atomik yazımda kaydet (ör. SQLite işlemi).
- **Deterministik anahtar.** Anahtarı rastgele değil girdiden türet: ör. `order:{lead_id}:{quote_id}`, `msg:{lead_id}:{channel}:{step}`. Böylece çökme sonrası yeniden deneme aynı anahtarı üretir ve sunucu çifti reddeder.
- **Değişmez olay günlüğü (event sourcing).** Agent'ın her kararını (gelen olay → karar → aksiyon → sonuç) yalnızca eklenen bir günlüğe yaz. Faydaları: hata ayıklama, jüriye "doğrulanabilir sonuç" gösterme, CRM görünümünü günlükten yeniden üretme.
- **Yazma ve okuma modelini ayır (CQRS).** Günlük doğruluk kaynağı; CRM kaydı ve dashboard ondan türeyen görünümler.
- **Tek müşteri, tek sıra.** Aynı lead'e ait olayları tek iş parçacığında sırayla işle (lead_id'ye göre bölümle) → eşzamanlılıktan doğan çift sipariş riski ortadan kalkar.
- **Kendi yazdığını oku.** CRM'e yazdıktan hemen sonra karar verirken önbellekteki eski veriye güvenme.

## Release It! (Nygard) — tam kitap; 33 desen/anti-desen özet kutusu
- **Her entegrasyon noktası bir gün bozulur.** Sandbox API, LLM API ve ses servisi için hata yolunu baştan yaz: hata kodu, yavaş cevap, asılı kalma, bozuk JSON.
- **Zaman aşımı her çağrıda.** Hiçbir dış çağrı sonsuza kadar beklemesin; zaman aşımından sonra gecikmeli ve üstel geri çekilmeli yeniden dene, **ama yalnızca aynı Idempotency-Key ile.**
- **Devre kesici.** Bir uç nokta art arda hata veriyorsa çağırmayı kes, belli süre sonra tek denemeyle yokla; durum değişikliğini logla.
- **Bölmeler (bulkhead).** Kanal başına ayrı kuyruk/işçi: e-posta servisi takılırsa sesli görüşmeler ve WhatsApp durmasın (3 kanal kırmızı çizgisi).
- **Hızlı başarısız ol.** Bir işi yapamayacağını baştan biliyorsan (devre açık, opt-out var, teklif yok) başlama; kaynağı boşa harcama.
- **Gerçekçi hacimle test.** 5 personayla çalışan şey 1.000 personada farklı davranır (hız limiti, kuyruk birikmesi). Tam havuzla yük testi yap.
- **Kendine saldırı.** Toplu kampanyada bütün personalara aynı anda mesaj atmak kendi hız limitine çarpmak demek → hız sınırlı kuyruk.
- **Test düzeneği.** Sahte sandbox sunucusu ile yavaş, boş ve bozuk cevapları simüle et; agent'ın davranışını bunlara karşı test et.
- **Sabit durum.** Sınırsız büyüyen önbellek, log ve bellek yok; ölçülü önbellek ve temizleme mekanizması.
- **Gecikmeye az maruz kal.** Konuşkan API kullanımı yerine gerekeni tek seferde al; aynı veriyi tekrar tekrar çekme.
