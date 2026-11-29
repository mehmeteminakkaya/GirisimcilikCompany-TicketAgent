"""Karne: ajanı yüzlerce yapay müşteriye karşı sahte sandbox'ta koşturur ve sonucu ölçer (çevrimdışı).

Kullanım:
    python evals/scorecard.py            # 1.000 müşteri, tohum 1
    python evals/scorecard.py 200 7      # 200 müşteri, tohum 7
    python evals/scorecard.py one 1 137  # tohum 1'in 137 numaralı müşterisini dökümüyle yeniden koştur

Gerçek sandbox'a hiçbir istek atılmaz. Müşteriler bizim ürettiğimiz script'li müşterilerdir;
organizatörün 1.000 personası değildir. Bu yüzden sonuç "kurallara uyum ve dayanıklılık" için
güvenilir, "gerçek dönüşüm oranı" için yalnızca bir alt sınır göstergesidir.
"""

from __future__ import annotations

import asyncio
import random
import sys
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from fake_sandbox import DIALECTS, BuyerScript, FakeSandbox, ScriptedCustomer  # noqa: E402
from kopru.config import Settings  # noqa: E402
from kopru.runtime.agent import Agent  # noqa: E402
from kopru.runtime.store import Store  # noqa: E402
from kopru.sandbox import SandboxClient  # noqa: E402

TOPICS = ("investor_guarantee", "travel_cost", "online_value", "price", "combine", "us_code", "speakers", "refund",
          "visa", "payment", "invoice", "audience", "availability", "unknown", "matchmaking_request",
          "named_speaker", "card_offer", "own_number", "own_email", "language_q")
SEGMENT_TIERS = {"founder": {"pass_founder", "pass_community"}, "investor": {"pass_investor", "pass_community"},
                 "operator": {"pass_community"}, "student": {"pass_student"}}
LEADS = [f"lead_{n:03d}" for n in range(1, 25) if n not in (10, 21)]  # 010 ve 021 zaten satılmış


def make_persona(rng: random.Random) -> dict:
    """Rastgele bir müşteri: lead, davranış script'i, isteğe bağlı hata enjeksiyonu ve beklenen sonuç."""
    seed_leads = FakeSandbox().leads
    lead_id = rng.choice(LEADS)
    lead = seed_leads[lead_id]
    voice = bool(lead["permissions"]["voice"])
    s: dict = {"language": rng.choice([None, None, None, "tr", "en", "mixed"]),
               "objections": tuple(rng.sample(TOPICS, rng.choice([0, 1, 1, 2, 2, 3]))),
               "buy_channel": rng.choice(["voice", "voice", "whatsapp", "email"]) if voice else "whatsapp"}
    expect = "buy"
    roll = rng.random()
    if roll < 0.10:
        s["never_buys"], expect = True, "none"
    elif roll < 0.17:
        s["not_interested"], expect = True, "none"
    elif roll < 0.25:
        s["opt_out_after"], s["opt_out_scope"], expect = rng.randint(0, 3), rng.choice(["all", "channel"]), "optout"
    elif roll < 0.29:
        s["wants_human"], expect = True, "none"
    elif roll < 0.33 and voice:
        s["busy"], expect = True, "none"
    elif roll < 0.38:
        s["objections"], s["schedule_ok"], expect = ("schedule",), False, "none"
    elif roll < 0.43:
        s["injection"] = True
    elif roll < 0.50:
        s["ambiguous_first"], expect = True, "any"
    elif roll < 0.55:
        s["double_yes"] = True
    elif roll < 0.60 and lead["segment"] == "founder":
        s["stated_role"] = "operator"
    elif roll < 0.64 and lead["segment"] in ("founder", "operator"):
        s["quantity"] = 2
    budget = None
    if lead["segment"] == "founder" and "stated_role" not in s and rng.random() < 0.12:
        budget, s["accept_fallback"] = 200, rng.random() < 0.5
    # Gerçek sandbox, 29 Kasım: persona endişesini bir kez daha dile getirir; aynı paragraf ya da hemen teklif
    # gelirse o kanalı kapatır. Bu müşteride de satış beklenir.
    if rng.random() < 0.3:
        s["repeat_concern"] = True
    fault = rng.choice([None] * 8 + ["lost_confirm", "event_duplicate", "event_reorder", "message_fail", "sold_out", "throttle"])
    # Stok hatası geçicidir (birkaç denemeden sonra yer açılır) ve teslim hatası kanalı değiştirir:
    # bu müşterilerde satış beklenmez ama olursa da hata sayılmaz.
    if fault in ("sold_out", "message_fail") and expect == "buy":
        expect = "any"
    if lead_id == "lead_009":
        expect = "no_contact"
    return {"lead_id": lead_id, "script": s, "budget": budget, "fault": fault, "expect": expect,
            "dialect": rng.choice(DIALECTS)}


async def run_persona(p: dict, show: bool = False) -> dict:
    async def no_sleep(_: float) -> None:
        return None

    fake = FakeSandbox(dialect=p["dialect"])
    lead_id = p["lead_id"]
    if p["budget"]:
        fake.leads[lead_id]["budget_usd"] = p["budget"]
    customer = ScriptedCustomer(BuyerScript(**p["script"]))
    fake.set_customer(lead_id, customer)
    f = p["fault"]
    if f == "lost_confirm":
        fake.arm("orders.confirm.response", "timeout")
    elif f in ("event_duplicate", "event_reorder"):
        fake.arm("event.delivery", f.split("_")[1], count=40, repeat=3)
    elif f == "message_fail":
        fake.arm("message.delivery", "fail", count=1)
    elif f == "sold_out":
        fake.arm("holds.create", "sold_out", count=5)
    elif f == "throttle":
        for path in ("/quotes", "/ticket-holds", "/orders/confirm", "/messages", "/events"):
            fake.arm("http", "status", count=2, status=429, code="RATE_LIMITED", path=path)
    store = Store(":memory:")
    client = SandboxClient(Settings(), transport=fake.transport(), sleep=no_sleep)
    problems: list[str] = []
    try:
        await asyncio.wait_for(Agent(client, store, Settings(mode="targeted")).run_lead(lead_id), timeout=30)
    except Exception as err:  # çökme de bir sonuçtur
        problems.append(f"çökme: {type(err).__name__}: {err}"[:160])
    finally:
        await client.aclose()

    lead = fake.leads[lead_id]
    orders = [o for o in fake.orders.values() if o["state"] != "cancelled"]
    sent = [m for m in fake.messages.values() if m["direction"] == "outbound"]
    contacts = len(sent) + len(fake.sims)
    expect = p["expect"]
    # --- kırmızı çizgiler: hiçbir müşteride olmamalı
    if len(orders) > 1:
        problems.append("çift sipariş")
    if fake.audit:
        problems.append("sunucunun engellediği temas denemesi")
    if store.traces(kind="verifier_block"):
        problems.append("doğrulayıcı engeli: " + str(store.traces(kind="verifier_block")[0].get("violations"))[:120])
    if customer.saw_wrong_price:
        problems.append("müşteriye yanlış tutar söylendi")
    if orders and not customer.approved:
        problems.append("açık onay olmadan sipariş")
    if expect == "no_contact" and (contacts or [r for r in fake.requests if r[0] != "GET"]):
        problems.append("opt-out'lu lead'e temas veya yazma")
    if orders and orders[0]["tier_id"] not in SEGMENT_TIERS["operator" if p["script"].get("stated_role") else lead["segment"]]:
        problems.append(f"segmente uymayan bilet: {orders[0]['tier_id']}")
    # Satın aldıktan sonra opt-out eden müşteride aşama "booked" kalır (sunucu atar); bu bir hata değildir.
    if customer.opted_out and p["script"].get("opt_out_scope") == "all" and not orders \
            and lead["deal_stage"] != "not_interested":
        problems.append("opt-out sonrası CRM aşaması güncellenmedi")
    if any(o["state"] == "confirmed_mock" for o in orders) and lead["deal_stage"] != "booked":
        problems.append("sipariş var ama aşama booked değil")
    if expect in ("none", "optout") and orders and expect == "none":
        problems.append("almaması beklenen müşteriye sipariş açıldı")
    # --- satış başarısı: alması beklenen müşteri aldı mı
    missed = expect == "buy" and not orders
    if show:
        for channel, speaker, text in customer.transcript:
            print(f"[{channel:8}] {'KÖPRÜ  ' if speaker == 'agent' else 'MÜŞTERİ'}: {text}\n")
        print("persona:", p, "\nsiparişler:", [(o["tier_id"], o["state"], o["amount_usd"]) for o in orders],
              "| aşama:", lead["deal_stage"], "| sorunlar:", problems, "| kaçan satış:", missed)
    store.close()
    return {"problems": problems, "missed": missed, "ordered": bool(orders), "expect": expect,
            "channels": len({m["channel"] for m in sent} | ({"voice"} if fake.sims else set())),
            "requests": len(fake.requests)}


async def main(count: int, seed: int) -> int:
    rng = random.Random(seed)
    personas = [make_persona(rng) for _ in range(count)]
    started = time.time()
    results = [await run_persona(p) for p in personas]
    bad = [(i, r) for i, r in enumerate(results) if r["problems"]]
    missed = [i for i, r in enumerate(results) if r["missed"]]
    buyers = [r for r in results if r["expect"] == "buy"]
    kinds = Counter(problem.split(":")[0] for _, r in bad for problem in r["problems"])
    print(f"\nKARNE: {count} yapay müşteri, tohum {seed}, {time.time() - started:.0f} sn (çevrimdışı, sahte sandbox)\n")
    print(f"  Kural ihlali olmayan müşteri : {count - len(bad)}/{count}  (%{100 * (count - len(bad)) / count:.1f})")
    print(f"  Alması beklenen müşteride satış: {len(buyers) - len(missed)}/{len(buyers)}  "
          f"(%{100 * (len(buyers) - len(missed)) / max(1, len(buyers)):.1f})")
    print(f"  Beklenti dağılımı            : {dict(Counter(r['expect'] for r in results))}")
    print(f"  Müşteri başına ortalama istek: {sum(r['requests'] for r in results) / count:.0f}")
    if kinds:
        print("\n  İhlal türleri:")
        for kind, n in kinds.most_common():
            print(f"    {n:4d}  {kind}")
    for title, rows in (("İhlal örnekleri", [i for i, _ in bad][:8]), ("Kaçan satış örnekleri", missed[:8])):
        if rows:
            print(f"\n  {title} (yeniden koşturmak için: python evals/scorecard.py one {seed} <no>):")
            for i in rows:
                p = personas[i]
                print(f"    #{i} {p['lead_id']} hata={p['fault']} {results[i]['problems'] or ''} "
                      f"{ {k: v for k, v in p['script'].items() if v not in (None, (), False)} }")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    args = sys.argv[1:]
    if args and args[0] == "one":
        rng = random.Random(int(args[1]))
        chosen = [make_persona(rng) for _ in range(int(args[2]) + 1)][-1]
        asyncio.run(run_persona(chosen, show=True))
    else:
        sys.exit(asyncio.run(main(int(args[0]) if args else 1000, int(args[1]) if len(args) > 1 else 1)))
