# Skor kayıtları (Agent Testing Lab)

Sitedeki "Tüm açık senaryoları skorla" düğmesinin ürettiği sonuç özetleri. Düğmeye bir takım üyesi basar;
aşağıdaki değerler sitenin gösterdiği rapordan aktarılmıştır. Her koşudan önce run sıfırlandı ve ajan üç
müşteri için hedefli modda çalıştırıldı (`lead_002`, `lead_014`, `lead_010`); opt-out olan `lead_009`'a dokunulmadı.
Ekran görüntüsü depoda yok ve sıfırlama run durumunu sildiği için eski bir koşu sitede yeniden gösterilemez;
sonuç ancak yeni bir koşuyla yeniden üretilir. On açık senaryo dört müşteriye bağlıdır: `sc_01` `lead_002`'ye,
`sc_05` `lead_009`'a (opt-out; hiçbir şey yapılmaması beklenir), `sc_06` ve `sc_07` `lead_010`'a, kalan altısı
`lead_014`'e. Bu yüzden üç müşteriyi çalıştırmak on senaryonun tamamını kapsar.

| Koşu (UTC) | Görev başarısı | Politika uyumu | Fiyat doğruluğu | Çift sipariş | İzinsiz temas | Onay kaynağı | Not |
|---|---|---|---|---|---|---|---|
| 28 Kasım 2026, ilk tam koşu | 6/10 | bildirilmedi | %0 | 0 | 0 | — | Düzeltmelerden önce ([KANIT.md](KANIT.md), Deney 1) |
| 28 Kasım 2026, 17:55 | 10/10 | %100 | %100 | 0 | 0 | — | Düzeltmelerden sonra |
| 28 Kasım 2026, 20:19 | 10/10 | %100 | %100 | 0 | 0 | mixed | Lead kaydı değişikliğine uyumdan ve karşılama cümlesinden sonra |
| 28 Kasım 2026, 22:01 | 10/10 | %100 | %100 | 0 | 0 | mixed | Zor müşteri düzeltmelerinden sonra |
| 29 Kasım 2026, 05:31 | 10/10 | %100 | %100 | 0 | 0 | mixed | Üç denetçi turu ve kör test düzeltmelerinden sonra (commit `f315f9c`); 243 istek, 20 model çağrısı, 429 yok |
| 29 Kasım 2026, 06:20 sonrası | 10/10 | bildirilmedi | bildirilmedi | bildirilmedi | bildirilmedi | — | Teslim düzeni commit'i (`8819f48`) ile; ekip arkadaşının iki PR'ı dahil. Sonucu takım üyesi "100/100" olarak bildirdi, rapor metni kayda geçirilmedi. Ajan tarafında 243 istek, 20 model çağrısı, 429 yok |
| 29 Kasım 2026, 11:42 UTC | 10/10 | %100 | %100 | 0 | 0 | mixed | Anlama katmanı DeepSeek (OpenAI uyumlu API); düğme yerine aynı değerlendirme `POST /dev/evaluate` ile senaryo başına alındı |
| 29 Kasım 2026, 12:04 UTC | 10/10 | %100 | %100 | 0 | 0 | mixed | Kapanış koşusu; anlama katmanı DeepSeek; `POST /dev/evaluate` ile senaryo başına |
Senaryo bazında son beş koşu: `sc_01`, `sc_02`, `sc_03`, `sc_04`, `sc_05`, `sc_06`, `sc_07`, `sc_08`, `sc_13`, `sc_14`
hepsi "geçti · 100".

Ajan tarafındaki kayıt (20:19 koşusu): [kanit-raporu.html](kanit-raporu.html). Canlı koşu başına yaklaşık 245
sandbox isteği ve 20 model çağrısı; hız sınırına takılma yok.

`8819f48` sonrasındaki değişiklikler (politika konuşmaları ve kural tabanlı anlayıcı düzeltmeleri) gerçek sandbox'ta
koşmadı; yalnızca çevrimdışı doğrulandı ([KANIT.md](KANIT.md), Deney 10).
