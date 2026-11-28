"""Tekrar güvenilirliği: aynı müşteri görevi k farklı koşulda da geçiyor mu? (çevrimdışı, sahte sandbox)

    python evals/reliability.py [görev sayısı=200] [k=8] [tohum=1]

Tek bir başarılı konuşma kanıt değildir. Burada her "görev" bir müşterinin niyetidir (hangi lead, hangi
itirazlar, alacak mı, vazgeçecek mi). Aynı görev k kez, her seferinde başka bir dil, satın alma kanalı,
hata enjeksiyonu ve yanıt biçimiyle koşturulur. İki ölçü raporlanır:

- deneme başarısı: tüm denemelerin geçme oranı,
- k'de k: bir görevin k denemesinin HEPSİNİN geçme oranı (müşteri hizmeti ajanları için önerilen ölçü;
  bkz. tau-bench, arXiv 2406.12045).

Bir deneme, kural ihlali yoksa ve alması beklenen müşteri aldıysa geçer.
"""

from __future__ import annotations

import asyncio
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "evals")]

from fake_sandbox import FakeSandbox  # noqa: E402
from scorecard import make_persona, run_persona  # noqa: E402

LANGUAGES = (None, "tr", "en", "mixed")
CHANNELS = ("voice", "whatsapp", "email")
FAULTS = (None, "lost_confirm", "event_duplicate", "throttle", None, "event_reorder", "message_fail", "sold_out")
FORMATS = ("site", "docs", "lean")


def task_kind(script: dict, expect: str) -> str:
    for flag, name in (("never_buys", "kararsız, almaz"), ("not_interested", "ilgisiz"), ("opt_out_after", "opt-out"),
                       ("wants_human", "insan ister"), ("busy", "meşgul"), ("injection", "talimat enjeksiyonu"),
                       ("ambiguous_first", "çekingen onay"), ("double_yes", "çift onay"), ("stated_role", "rol değişimi"),
                       ("quantity", "birden çok bilet")):
        if script.get(flag) is not None and script.get(flag) is not False:
            return name
    if script.get("schedule_ok") is False:
        return "tarih çakışması"
    return "opt-out kayıtlı" if expect == "no_contact" else "itirazlı alıcı" if script.get("objections") else "düz alıcı"


def variants(base: dict, k: int, rng: random.Random) -> list[dict]:
    """Aynı görevin k koşulu. Müşterinin niyeti aynı kalır; çevre değişir."""
    voice_ok = bool(FakeSandbox().leads[base["lead_id"]]["permissions"]["voice"])
    offset = rng.randrange(24)
    out = []
    for i in range(k):
        n = offset + i
        script = dict(base["script"])
        script["language"] = LANGUAGES[n % len(LANGUAGES)]
        script["buy_channel"] = CHANNELS[n % len(CHANNELS)] if voice_ok else ("whatsapp", "email")[n % 2]
        objections = list(script.get("objections", ()))
        rng.shuffle(objections)
        script["objections"] = tuple(objections)
        fault = FAULTS[n % len(FAULTS)]
        expect = base["expect"]
        if fault in ("sold_out", "message_fail") and expect == "buy":
            expect = "any"  # geçici stok ya da teslim hatasında satış beklenmez; kural ihlali yine sayılır
        out.append({**base, "script": script, "fault": fault, "expect": expect, "dialect": FORMATS[n % len(FORMATS)]})
    return out


async def main(tasks: int, k: int, seed: int) -> int:
    rng = random.Random(seed)
    bases: list[dict] = []
    while len(bases) < tasks:
        p = make_persona(rng)
        if p["fault"] is None:  # hata enjeksiyonu denemelerde sistematik olarak dolaştırılır
            bases.append(p)
    started = time.time()
    by_kind: dict[str, list[int]] = defaultdict(list)
    trials = passed = 0
    failures: list[tuple[int, int, dict, dict]] = []
    conditions: Counter = Counter()
    for t, base in enumerate(bases):
        ok = 0
        for j, p in enumerate(variants(base, k, rng)):
            r = await run_persona(p)
            good = not r["problems"] and not r["missed"]
            ok += good
            conditions[("hata", p["fault"] or "yok", good)] += 1
            conditions[("biçim", p["dialect"], good)] += 1
            if not good:
                failures.append((t, j, p, r))
        trials, passed = trials + k, passed + ok
        by_kind[task_kind(base["script"], base["expect"])].append(ok)
    all_k = sum(1 for oks in by_kind.values() for ok in oks if ok == k)
    print(f"\nTEKRAR GÜVENİLİRLİĞİ: {tasks} görev x {k} koşul = {trials} konuşma, tohum {seed}, "
          f"{time.time() - started:.0f} sn (çevrimdışı, sahte sandbox)\n")
    print(f"  Deneme başarısı        : {passed}/{trials}  (%{100 * passed / trials:.1f})")
    print(f"  {k}'de {k} geçen görev     : {all_k}/{tasks}  (%{100 * all_k / tasks:.1f})\n")
    print(f"  {'Görev türü':24} {'görev':>6} {k}'de {k}")
    for kind, oks in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        print(f"  {kind:24} {len(oks):6d} {sum(1 for ok in oks if ok == k):4d}/{len(oks)}")
    for title in ("hata", "biçim"):
        names = sorted({name for (group, name, _) in conditions if group == title})
        print(f"\n  Koşul ({title}): " + ", ".join(
            f"{name} {conditions[(title, name, True)]}/{conditions[(title, name, True)] + conditions[(title, name, False)]}"
            for name in names))
    for t, j, p, r in failures[:10]:
        print(f"\n  KALAN görev {t} koşul {j}: {p['lead_id']} hata={p['fault']} biçim={p['dialect']} "
              f"{r['problems'] or 'kaçan satış'}\n    {p['script']}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    args = [int(a) for a in sys.argv[1:4]]
    sys.exit(asyncio.run(main(*(args + [200, 8, 1][len(args):]))))
