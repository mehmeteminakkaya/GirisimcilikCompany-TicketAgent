# Girişimcilik Company: Ticket Agent (Global Connect Diaspora AI Sales Challenge)

Hackathon için outbound AI satış agent'ı. Agent, sanal sandbox'ta (ses simülasyonu, WhatsApp ve e-posta) sentetik diaspora personalarına Girişimciler Global Connect 2027 bileti satar.

> Kırmızı çizgi: Sandbox dışına hiçbir istek gönderilmez ve gerçek kişisel veri kullanılmaz. Aksi halde toplam puan 0 olur.

## Klasörler

| Yol | Ne var |
|---|---|
| [`Global Connect — Hackathon Case (1).pdf`](<Global Connect — Hackathon Case (1).pdf>) | Organizatörün case brief'i |
| [`site/`](site/README.md) | Hackathon sitesinin (hackathon.girisimciler.co) tam kopyası: kurallar, biletler, kampanyalar, 24 CRM lead'i, test senaryoları, **API sözleşmesi** (`openapi.json` + okunur özet). Başlangıç için [site/README.md](site/README.md) dosyasındaki "kritik bulgular" bölümünü okuyun. |
| [`playbook/kitap-notlari.md`](playbook/kitap-notlari.md) | 12 satış, psikoloji ve sistem kitabından çıkarılan 20 maddelik agent kural seti ve kitap kitap notlar |
| [`plan/PLAN.md`](plan/PLAN.md) | Uygulama planı: mimari, modüller, fazlar, test planı, açık sorular |

## Notlarda kullanılan kitaplar
Kitapların PDF'leri telif hakkı nedeniyle bu repoda yok; çıkarımlar `playbook/` altında.

SPIN Selling (Rackham) · Gap Selling (Keenan) · The Culture Map (Meyer) · Never Split the Difference (Voss) · The Challenger Sale (Dixon & Adamson) · Fanatical Prospecting (Blount) · Pre-Suasion (Cialdini) · Thinking, Fast and Slow (Kahneman) · Made to Stick (Heath & Heath) · Conversational Design (Hall) · Designing Data-Intensive Applications (Kleppmann) · Release It! (Nygard)

## Kurulum (kod gelince)
- `.env` dosyasına `SANDBOX_API_KEY` ve `ANTHROPIC_API_KEY` yazılır. `.env` asla commit'lenmez.
- API base: `https://hackathon.girisimciler.co/api/v1`
