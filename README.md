# Girişimcilik Company: Ticket Agent (Global Connect Diaspora AI Sales Challenge)

Hackathon için outbound AI satış agent'ı. Agent, sanal sandbox'ta (ses simülasyonu, WhatsApp ve e-posta) sentetik diaspora personalarına Girişimciler Global Connect 2027 bileti satar.

> Kırmızı çizgi: Sandbox dışına hiçbir istek gönderilmez ve gerçek kişisel veri kullanılmaz. Aksi halde toplam puan 0 olur.

## Klasörler

| Yol | Ne var |
|---|---|
| [`Global Connect — Hackathon Case (1).pdf`](<Global Connect — Hackathon Case (1).pdf>) | Organizatörün case brief'i |
| [`site/`](site/README.md) | Hackathon sitesinin (hackathon.girisimciler.co) tam kopyası: kurallar, biletler, kampanyalar, 24 CRM lead'i, test senaryoları, **API sözleşmesi** (`openapi.json` + okunur özet). Başlangıç için [site/README.md](site/README.md) dosyasındaki "kritik bulgular" bölümünü okuyun. |
| [`playbook/kitap-notlari.md`](playbook/kitap-notlari.md) | 12 satış, psikoloji ve sistem kitabından çıkarılan 20 maddelik agent kural seti ve kitap kitap notlar |
| [`plan/PLAN.md`](plan/PLAN.md) | Ana plan (v2): kazanma tezi, mimari, fazlar, iş paylaşımı, riskler. Dört eki var: [API akışları](plan/EK-A-api-akislari.md), [konuşma tasarımı](plan/EK-B-konusma-tasarimi.md), [test ve değerlendirme](plan/EK-C-test-ve-degerlendirme.md), [demo ve teslim](plan/EK-D-demo-ve-teslim.md) |
| [`agent/`](agent/README.md) | Ajanın kodu ("Köprü"), sandbox'ın sahte kopyası ve testler. Tamamı çevrimdışı çalışır. |
| [`docs/DURUM.md`](docs/DURUM.md) | Güncel durum: neler çalışıyor, neler bekliyor, hangi varsayımlar keşifte doğrulanacak |

## Notlarda kullanılan kitaplar
Kitapların PDF'leri telif hakkı nedeniyle bu repoda yok; çıkarımlar `playbook/` altında.

SPIN Selling (Rackham) · Gap Selling (Keenan) · The Culture Map (Meyer) · Never Split the Difference (Voss) · The Challenger Sale (Dixon & Adamson) · Fanatical Prospecting (Blount) · Pre-Suasion (Cialdini) · Thinking, Fast and Slow (Kahneman) · Made to Stick (Heath & Heath) · Conversational Design (Hall) · Designing Data-Intensive Applications (Kleppmann) · Release It! (Nygard)

## Hızlı başlangıç (çevrimdışı)

Python 3.11 veya üstü gerekir. Aşağıdaki komutlar gerçek sandbox'a ve model API'sine hiçbir istek atmaz.

```powershell
cd agent
pip install -e ".[dev,llm]"
python -m pytest -q
python evals/scorecard.py 1000 7
python evals/replay.py lead_014 "Buyrun." "Fiyat ne kadar?"
```

Jüri için özet [docs/TEK-SAYFA.md](docs/TEK-SAYFA.md), ölçümler [docs/KANIT.md](docs/KANIT.md), takım kılavuzu [docs/Kopru-nasil-calisir.pdf](docs/Kopru-nasil-calisir.pdf), demo akışı [docs/DEMO.md](docs/DEMO.md).

Gerçek sandbox'a bağlanmak kod düzeyinde kilitlidir. Kilidin nasıl açılacağı [agent/.env.example](agent/.env.example) dosyasında; anahtarlar yalnızca `.env` dosyasına yazılır ve asla commit'lenmez.
