# Demo: 3 dakika 40 saniye

Sıra bilinçli: **önce hata, sonra düzeltme, sonra rakam.** Jüri "çalışıyor" cümlesini her takımdan duyar;
"şurada bozuldu, böyle davrandı, böyle ölçtük" cümlesini az takımdan duyar.

Kural: canlı bölümde gerçek API çağrısı ve sitedeki sandbox durumu gösterilir. Ekranın solunda terminal
(büyük yazı), sağında site. Üç rol: anlatan, klavyedeki, süreyi tutan.

## Akış

| Süre | Ekranda | Söylenen |
|---|---|---|
| 0:00–0:20 | Başlık slaytı | "Köprü bilet satan bir bot değil. Para işlemi yapan bir satış ajanının kural çiğneyememesi için yazılmış bir katman. Yapay zekâ konuşur ve anlar; fiyatı, siparişi ve izni kod uygular." |
| 0:20–1:00 | Terminal: canlı koşu başlar (komut 1). Sağda sitenin Sesli Simülasyon sayfası | "Şu an gerçek sandbox'ta bir lead'i arıyoruz. Müşteri organizatörün personası; ne diyeceğini bilmiyoruz. Fiyatı ajan hesaplamıyor, her seferinde sunucudan teklif alıyor." |
| 1:00–1:35 | `docs/kanit-raporu.html` | "Bu sayfa ajanın kendi kayıtlarından üretiliyor. Her turun altında dayandığı kayıtlar ve "ajan şöyle anladı" satırı var: şu fiyat şu tekliften, şu cevap şu SSS'den. Müşteriyi anlayan Claude; 16 zor cümlede Claude 16, kurallar 8 doğru anladı. Yeşil çizgili cümleyi model yazdı; içinde sayı, söz ya da soru varsa gönderilmiyor." |
| 1:35–2:15 | Terminal: komut 2 (kayıp yanıt testi), sonra komut 3 | "Şimdi bozalım. Sunucu siparişi yazıyor ama yanıt bize ulaşmıyor. Çoğu ajan burada ikinci siparişi açar. Köprü aynı anahtarla tekrar deniyor: tek sipariş. Aynısını süreci sekiz farklı noktada öldürerek de sınadık." |
| 2:15–2:45 | Slayt: "28 Kasım akşamı" | "Gerçek bir hata: organizatör 28 Kasım akşamı lead kaydından izinleri kaldırdı. Ajanımız izin göremeyince 28 istekte **kimseye ulaşmadı**. Yanlış kişiye ulaşmaktansa sustu. Düzelttik, aynı akşam 10'da 10 aldık." |
| 2:45–3:20 | Terminal: komut 4 çıktısı (önceden koşturulmuş) | "Tek başarılı konuşma kanıt değil. 200 müşteri görevini sekizer farklı koşulda koşturduk: başka dil, başka kanal, kayıp yanıt, hız sınırı, karışık olay sırası. 1.600 konuşmanın hepsi geçti. Bu ölçüm kendi simülatörümüzde; organizatörün personaları farklı davranabilir." |
| 3:20–3:40 | Sitede sipariş ve CRM kaydı; kapanış | "Küçük bir satış ekibi için: her lead'e aynı gün, izinli kanaldan ulaşılır; izin ihlali ve yanlış vaat kişinin dikkatine değil sisteme bağlıdır; insan yalnızca gereken yerde devreye girer ve özeti hazır bulur. Sınırımız: cümlelerin gövdesi şablon, gecikmeli takip yok." |

Akılda kalması gereken an 1:35–2:15: kayıp yanıta rağmen tek sipariş.

## Komutlar

Hepsi `agent/` dizininde çalışır.

```powershell
# 1. Canlı koşu (gerçek sandbox; yaklaşık 60-95 istek, 40-60 saniye)
python evals/live_run.py run lead_014 sc_08

# 2. Kayıp yanıt: sunucu siparişi yazar, yanıt kaybolur (çevrimdışı, 2 saniye)
python -m pytest -q tests/test_chaos.py -k lost_confirm

# 3. Süreç sekiz noktada ölür, ses görüşmesinin ortasında ölür (çevrimdışı)
python -m pytest -q tests/test_chaos.py -k crash

# 4. Tekrar güvenilirliği: 200 görev x 8 koşul (çevrimdışı, yaklaşık 1 dakika; sahneden ÖNCE koşturulur)
python evals/reliability.py 200 8 1

# Kanıt sayfasını son canlı koşudan yeniden üretir
python evals/report.py
```

## Sunumdan 15 dakika önce

1. Run sıfırlanır (sitedeki düğmeyle, bir takım üyesi basar) ve `agent/kopru_live.sqlite` silinir.
2. Yedek olarak bir lead önceden koşturulur (`lead_002 sc_01`) ve `python evals/report.py` ile sayfa üretilir.
   Sahnedeki canlı koşu yavaşlarsa bu hazır sayfa ve sitedeki mevcut sipariş gösterilir.
3. Komut 4 koşturulur; çıktısı terminalde hazır bekler.
4. `python run.py doctor`: anahtar, erişim, run kimliği, Claude bağlantısı.
5. Ekran kaydı alınır (yalnızca son çare; kullanılırsa nedeni söylenir).

## Bir şey ters giderse

| Sorun | Yapılacak |
|---|---|
| Canlı koşu 60 saniyeyi aşıyor | Beklenmez; hazır rapor sayfasına ve sitedeki mevcut siparişe geçilir |
| Müşteri satın almadı | Sorun değil: "ısrar etmedi, teklifi yazılı gönderdi, CRM'e işledi" diye anlatılır |
| Ajan hiç temas etmedi | İzin okunamamıştır; bu da gösterilecek davranıştır, yedek lead'e geçilir |
| Claude yanıt vermiyor | Ajan kural tabanlı anlayıcıyla devam eder; bunu söyleyin |
| Ağ yok | Çevrimdışı komutlar (2, 3, 4) ve hazır rapor sayfası |

Sunumdan önce beş kez baştan sona prova yapın; biri bilerek ağ kesikken olsun.

## Jüri sorarsa

| Soru | Yanıt |
|---|---|
| Modelin uydurmasını nasıl engelliyorsunuz? | Model fiyat ve kural cümlesi yazmıyor. Yazdığı tek cümle sayı, söz ve soru içeremiyor; giden her metin 15 kuraldan geçiyor. 18 zararlı cümleyle denedik, hiçbiri gönderilmedi. |
| Müşterinin gerçekten "evet" dediğini nereden biliyorsunuz? | Onayın hakemi sunucu. Sunucuda onay kaydı yoksa sipariş oluşmuyor; ajan bileti ve fiyatı geri okuyup soruyor. |
| Fiyat ya da stok değişirse? | Teklif her seferinde sunucudan alınıyor; eski teklif reddedilirse yenisi alınıp müşteriye söyleniyor ve onay yeniden isteniyor. |
| Neden serbest bir agent değil? | Buradaki hatalar pahalı ve geri alınamaz. Modeli dil için, kodu kurallar için kullanıyoruz. 16 zor cümlede model 16, kurallar 10 doğru anladı; ikisini birlikte kullanıyoruz. |
| 1.000 personada nasıl davranır? | Lead başına sıra, sınırlı eşzamanlılık, Retry-After'a uyum. Sahte sandbox'ta 21 lead sırayla 22,7 saniye, eşzamanlı 2,1 saniye. Gerçek sandbox'ta eşzamanlı ölçmedik. |
| Maliyet ve gecikme? | Müşteri turu başına bir model çağrısı, ortalama 2,3 saniye, yaklaşık 3.700 girdi ve 180 çıktı token. |
| En zayıf yanınız? | Kendi simülatörümüz organizatörünkiyle aynı değil; cümleler şablon; gecikmeli takip yok. |
| Gerçek hayatta kullanılır mı? | Bu bir sandbox çalışması. Gerçek kullanım ayrı izin ve uyum tasarımı ister. İzin kapısı, kayıt ve insana devir mimaride hazır; ilk adım gerçek bir organizatörle, yalnızca yazılı kanalda ve insan onayıyla denemek. |
