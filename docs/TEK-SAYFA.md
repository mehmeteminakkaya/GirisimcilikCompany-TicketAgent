# Köprü — tek sayfalık teknik açıklama

Takım MDCB · Global Connect Diaspora AI Sales Challenge · 29 Kasım 2026

**Ne.** Sentetik müşterilere etkinlik bileti satan outbound satış ajanı. Sesli simülasyon, sanal WhatsApp ve
sanal e-postayı tek konuşma olarak yürütür; CRM, teklif, yer ayırma ve siparişi sandbox API'si üzerinden yönetir.
Fikir: **yapay zekâ anlar, kod karar verir ve giden her metni kod denetler.**

```
mesaj → temizle → anla (Claude, JSON şema) → karar (kod) → yaz (şablon) → doğrula (15 kural) → gönder
```

**Nasıl.**
1. Claude (`claude-fable-5-2`) müşterinin mesajını sabit şemaya çevirir; adımı, fiyatı ve siparişi kod belirler. Claude yoksa kural tabanlı anlayıcı devralır.
2. Her tutar ve kampanya kodu sunucunun teklifinden gelir; ajan fiyat hesaplamaz.
3. Giden metin doğrulayıcıdan geçer: kaynaksız tutar, garanti, olmayan sipariş, "seyahat dahil", aciliyet, ödeme isteme. Geçmezse olgu içermeyen güvenli yanıt gider, ekibe görev açılır.
4. Her yan etkinin adımdan türeyen bir idempotency anahtarı vardır; olay yalnızca "şu müşteriye bak" sinyalidir.
5. İzin her temastan önce taze okunur; okunamazsa temas edilmez. Müşterinin yazdığı kart, IBAN, telefon silinir.

**Kanıt** (ayrıntı: [KANIT.md](KANIT.md), skorlar: [skor-kayitlari.md](skor-kayitlari.md))

| Ölçüm | Sonuç |
|---|---|
| Gerçek sandbox, 10 açık senaryo | İlk koşu 6/10; düzeltmelerden sonra beş sıfırlamada 10/10 (28 ve 29 Kasım) |
| Çevrimdışı testler | 807 geçiyor |
| 1.000 yapay müşteri (kural tabanlı anlayıcıyla, 3 tohum) | Kural ihlali 0, kaçan satış 0 |
| Aynı müşteri 8 farklı koşulda, 200 görev | 200'ü de 8'de 8 |
| Müşteriyi anlama, 16 zor cümle | Claude 16, kurallar 12 |
| Zor müşteri (müşteriyi ve hakemi başka modeller oynar), 28 konuşma | Kural ihlali 0; hakemden geçen 9; kalite 2,6/5 |
| Süreç 8 noktada öldürülür | Tek sipariş, yinelenen mesaj yok |

**Track.** Ana: C (güvenilir sipariş) ve B (çok kanallı durum). Kanıt katmanı: D. A karar testleriyle karşılanır.

**Bilinen sınırlamalar.**
- Beş canlı 10/10 koşusu küçük bir örnektir ve hepsi hedefli moddadır; son çevrimdışı düzeltmeler canlıda koşmadı; otomatik mod ve eşzamanlı çalışma gerçek sandbox'ta denenmedi.
- Konuşma kalıp gibi: gövdeyi şablonlar yazar; zor müşteride kalite 2,6/5.
- Kanıt tur düzeyinde tutulur (son canlı koşuda 23 turun 19'u); tutar ve kod dışındaki cümleler kurallarla denetlenir, tek tek kayda bağlanmaz.
- Gecikmeli takip yok; eşzamanlı çalışma yalnızca sahte sandbox'ta ölçüldü; gizli senaryolar ölçülemedi.
- Sandbox çalışmasıdır; gerçek kişilere ulaşmak ayrı izin ve uyum tasarımı gerektirir.

**Kurulum.** `cd agent`, `pip install -e ".[dev,llm]"`, `python -m pytest -q`. Gerçek sandbox ve Claude için `agent/.env`.
