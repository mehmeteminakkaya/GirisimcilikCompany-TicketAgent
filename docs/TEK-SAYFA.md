# Köprü — tek sayfalık teknik açıklama

Takım MDCB · Global Connect Diaspora AI Sales Challenge · Son güncelleme: 28 Kasım 2026

## Ne yaptık

Köprü, sentetik müşterilere etkinlik bileti satan bir outbound satış ajanı. Sesli simülasyon, sanal WhatsApp
ve sanal e-postayı tek bir konuşma olarak yürütür; CRM'i, teklifi, yer ayırmayı ve siparişi sandbox API'si
üzerinden yönetir. Farkı şu: **ajan söylediği her cümleyi bir kayda bağlamak zorunda ve kural çiğneyen bir
cümleyi gönderemiyor.**

## Nasıl çalışıyor

```
müşteri mesajı → temizle → anla (Claude) → karar ver (kod) → yaz (şablon + karşılama) → doğrula → gönder
                    │            │               │                    │                    │
              kart/telefon   sabit şema     hamle maskesi      fiyat sunucudan      17 kural; geçmezse
              silinir        (JSON)         ve iş kuralları    kanıt kartlarıyla    güvenli yanıt + görev
```

1. **Kod karar verir, model anlar.** Claude (`claude-fable-5-2`, orta efor) müşterinin mesajını sabit bir
   şemaya çevirir. Hangi adımın atılacağına, fiyata ve siparişe kod karar verir. Claude ulaşılamazsa kural
   tabanlı anlayıcı devreye girer; ajan durmaz.
2. **Fiyat hesaplanmaz, sunucudan alınır.** Tutar yalnızca teklif yanıtından ya da liste fiyatından gelir.
3. **Giden her metin doğrulayıcıdan geçer.** Kaynaksız tutar, bilinmeyen kod, garanti vaadi, olmayan sipariş,
   "seyahat dahil" iddiası, kanıtsız aciliyet, ödeme bilgisi isteme, dış adres gibi 17 kural. Modelin yazdığı
   tek serbest cümle (karşılama) ayrıca sayı, söz ve soru içeremez.
4. **Her yan etkinin adımdan türeyen bir anahtarı var.** Yanıt kaybolsa, olay iki kez gelse, süreç ortada
   ölse de sonuç tek sipariş ve tek mesajdır. Olay yalnızca "şu lead'e bak" sinyalidir; karar her seferinde
   sunucudaki güncel duruma göre verilir.
5. **İzin her temastan hemen önce taze okunur.** Opt-out olan lead'e temas denenmez; müşterinin konuşmada
   söylediği opt-out sunucudan daha kısıtlayıcı yorumlanır.

## Kanıt (ayrıntı ve yeniden üretim: [KANIT.md](KANIT.md))

| Ölçüm | Sonuç |
|---|---|
| Gerçek sandbox, 10 açık senaryo | İlk tam koşu 6/10; düzeltmelerden sonra sıfırlanmış run'larda üç kez 10/10 (17:55, 20:19 ve 22:01 UTC) |
| Çevrimdışı testler | 451 geçti; sahte sandbox'ı kullanan her test iki yanıt biçiminde koşar |
| 1.000 yapay müşterilik karne, 6 farklı tohum | 6.000 müşteride kural ihlali 0; alması beklenen 2.623 müşterinin 2.623'ünde satış |
| Tekrar güvenilirliği: 200 görev, her biri 8 farklı koşulda | 1.600 konuşmanın hepsi geçti; 200 görevin 200'ü 8'de 8 (iki tohumda) |
| Müşteriyi anlama, 16 zor cümle | Claude 16/16, kural tabanlı anlayıcı 8/16 |
| Süreç 8 farklı noktada öldürülür | Yeniden başlatınca tek sipariş, aynı sayıda mesaj |
| 21 lead, eşzamanlı işleme | Sırayla 22,7 sn; 4'lü 7,8 sn; hepsi birden 2,1 sn; sonuç aynı |
| Model çağrısı | Tur başına 1 çağrı, ortalama 2,3 sn, yaklaşık 3.700 girdi ve 180 çıktı token |

## Track beyanı

Ana track'ler **C (Reliable Booking & Recovery)** ve **B (Stateful Omnichannel Orchestration)**; kanıt katmanı
**D (Evaluation-Driven Improvement)**. A, karar motorunun testleriyle karşılanır.

## Güvenlik ve uyum

- İstemci tek bir host'a istek atabilir; gerçek sandbox varsayılan olarak kilitlidir.
- Ajan her kanaldaki ilk mesajda yapay zekâ olduğunu söyler; insan olduğunu iddia edemez.
- Bu sandbox'ta ödeme alınmaz. Ajan kart bilgisi istemez; müşteri kendiliğinden kart numarası, telefon ya da
  e-posta adresi yazarsa bu bilgi işlenmeden silinir ve modele, CRM'e, kayıtlara ulaşmaz.
- İnsana devir, geri arama ve yanıtlanamayan soru CRM'de takip görevi olarak açılır.

## Bilinen sınırlamalar

- **Gerçek sandbox'taki 10/10 iki koşuya dayanır.** İkisi de açık senaryolardı; daha çok tekrar ve gizli
  senaryolar ölçülmedi.
- **Kendi müşteri simülatörümüz organizatörün personalarının aynısı değil.** Karnedeki oranlar gizli
  senaryolardaki sonucu garanti etmez.
- **Cümleleri şablonlar yazar.** Model yalnızca yanıtın başına tek bir karşılama cümlesi ekler; bu yüzden
  konuşma güvenli ama yer yer kalıp gibidir.
- **Gecikmeli takip yok.** "Üç gün sonra yeniden yaz" türü zamanlayıcılar yazılmadı; ajan olay geldikçe ve
  çalıştırıldıkça ilerler.
- **Eşzamanlı çalışma yalnızca sahte sandbox'ta ölçüldü.** Gerçek sandbox'ın eşzamanlılık sınırı bilinmiyor.
- **Tek model sağlayıcısına bağlı.** Kesintide kural tabanlı anlayıcı yalnızca temel ifadeleri tanır.
- **Yerel durum tek dosyalı SQLite.** Birden çok sunucuya yayılmak için depo katmanı değişmelidir.
- **Yalnızca Türkçe ve İngilizce.** Ses kanalı metin tabanlıdır; konuşma tanıma ve seslendirme yoktur.
- Gerçek kişilere ulaşmak ayrı izin, yargı alanı ve tele-pazarlama uyumu tasarımı gerektirir; bu proje bunu
  kapsamaz.

## Kurulum

```powershell
cd agent
pip install -e .
python -m pytest -q
```

Gerçek sandbox için `agent/.env` içine `SANDBOX_API_KEY` ve `KOPRU_ALLOW_REAL_SANDBOX=1` yazılır;
Claude için `ANTHROPIC_API_KEY` ve `KOPRU_LLM_BACKEND=claude`.
