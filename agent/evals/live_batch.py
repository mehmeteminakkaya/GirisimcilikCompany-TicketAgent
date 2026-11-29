"""GERÇEK sandbox'ta rastgele müşterilerle toplu koşu. Yalnızca kullanıcının açık onayıyla kullanılır.

    python evals/live_batch.py 20            # henüz temas edilmemiş, izni açık rastgele 20 müşteri
    python evals/live_batch.py 20 4 lead_101 lead_102   # eşzamanlılık 4; kimlikler elle verilebilir

Her müşterinin dökümü ve son durumu .kesif/batch_<zaman>/ altına yazılır; sonunda özet basılır.
Senaryo numarası verilmez. Opt-out olan ve daha önce temas edilmiş müşteriler seçilmez.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "evals")]

from kopru.llm.claude import make_understander  # noqa: E402
from kopru.llm.writer import make_writer  # noqa: E402
from kopru.runtime.agent import Agent  # noqa: E402
from kopru.runtime.store import Store  # noqa: E402
from kopru.sandbox import SandboxClient  # noqa: E402
from live_run import OUT, settings  # noqa: E402

TRACES = ("verifier_block", "safe_fallback", "voice_failed", "voice_turn_failed", "voice_end_failed", "crm_failed",
          "BLOCKED_BY_SERVER", "contact_skipped", "repeat_avoided", "REPLY_CAP", "ack_rejected")


async def main(count: int, parallel: int, chosen: list[str]) -> None:
    stamp = time.strftime("%H%M%S")
    out = Path(os.environ["KOPRU_BATCH_DIR"]) if os.environ.get("KOPRU_BATCH_DIR") else OUT / f"batch_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    cfg = replace(settings(), db_path=str(out / "kopru.sqlite"), max_parallel_leads=parallel)
    client, store = SandboxClient(cfg), Store(cfg.db_path)
    understander = make_understander(cfg)
    agent = Agent(client, store, cfg, understander=understander, writer=make_writer(cfg))
    started = time.time()
    try:
        await agent.sync_run()
        state = (await client._request("GET", f"runs/{agent.run['run_id']}/state")).data
        if not chosen:
            fresh = [x["lead_id"] for x in state["leads"]
                     if x.get("deal_stage") == "new" and not x.get("permissions", {}).get("opted_out_all")
                     and any(x.get("permissions", {}).get(c) for c in ("voice", "whatsapp", "email"))]
            skip = os.environ.get("KOPRU_BATCH_EXCLUDE_DB")  # başka bir koşunun müşterileri seçilmez
            if skip:
                import sqlite3
                taken = {r[0] for r in sqlite3.connect(skip).execute("select lead_id from lead_ctx")}
                fresh = [lead for lead in fresh if lead not in taken]
            ids_file = os.environ.get("KOPRU_BATCH_EXCLUDE_IDS")  # dosyadaki müşteriler seçilmez
            if ids_file:
                banned = set(Path(ids_file).read_text(encoding="utf-8").split())
                fresh = [lead for lead in fresh if lead not in banned]
            segments = [x for x in os.environ.get("KOPRU_BATCH_SEGMENTS", "").split(",") if x]
            if segments:  # öncelik: yalnızca istenen segmentler (ör. operator,founder,student)
                seg: dict[str, str] = {}
                cursor = None
                for _ in range(20):  # segment yalın lead kaydında: /leads sayfalanarak okunur
                    params = {"limit": 100, **({"cursor": cursor} if cursor else {})}
                    page = (await client._request("GET", "leads", params=params)).data
                    seg.update({x["id"]: x.get("segment") for x in page.get("data", [])})
                    cursor = page.get("next_cursor") or (page.get("page") or {}).get("next_cursor")
                    if not cursor:
                        break
                fresh = [lead for lead in fresh if seg.get(lead) in segments]
            chosen = random.sample(fresh, min(count, len(fresh)))
        print("seçilen:", " ".join(chosen), flush=True)
        for lead_id in chosen:
            agent._targets[lead_id] = None
        await agent._wake_many([(lead_id, ()) for lead_id in chosen])
        limit = float(os.environ.get("KOPRU_BATCH_SECONDS", "0") or 0)
        if limit:  # süre sınırı: dolunca durulur, dökümler yine yazılır
            await asyncio.wait_for(agent.run_until_idle(max_rounds=600), timeout=limit)
        else:
            await agent.run_until_idle(max_rounds=600)
    except BaseException as err:  # noqa: BLE001
        import traceback
        print("HATA:", repr(err), flush=True)
        traceback.print_exc()
    summary = []
    for lead_id in chosen:
        data = store.load_ctx(lead_id) or {}
        lines = [f"[{t['channel']:8}] {'KÖPRÜ  ' if t['speaker'] == 'agent' else 'MÜŞTERİ'}: {t['text']}"
                 for t in data.get("transcript", [])]
        order = data.get("order") or {}
        row = {"lead": lead_id, "segment": data.get("segment"), "lang": data.get("language"), "stage": data.get("crm_stage"),
               "tier": data.get("tier_id"), "order": order.get("state"), "amount": order.get("amount_usd"),
               "quote": (data.get("quote") or {}).get("final_price_usd"), "suppressed": data.get("suppressed"),
               "handoff": bool(data.get("handoff")), "not_interested": data.get("not_interested"),
               "turns": len(lines), "objections": [o.get("type") for o in data.get("objections", [])],
               "traces": {k: len([t for t in store.traces(kind=k) if t.get("lead_id") == lead_id]) for k in TRACES}}
        row["traces"] = {k: v for k, v in row["traces"].items() if v}
        summary.append(row)
        (out / f"{lead_id}.txt").write_text("\n\n".join(lines) + "\n\n" + json.dumps(row, ensure_ascii=False, indent=1) + "\n\n"
                                            + json.dumps([t for t in store.traces() if t.get("lead_id") == lead_id and t.get("kind") in TRACES + ("understand",)],
                                                         ensure_ascii=False)[:20000], encoding="utf-8")
    (out / "ozet.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    sold = [r for r in summary if r["order"]]
    print(f"\nKLASÖR: {out}")
    print(f"müşteri {len(summary)} | sipariş {len(sold)} | devir {sum(r['handoff'] for r in summary)} | "
          f"ilgisiz {sum(bool(r['not_interested']) for r in summary)} | opt-out {sum(bool(r['suppressed']) for r in summary)}")
    for r in summary:
        print(f"  {r['lead']} {str(r['segment']):9} {str(r['tier']):15} sipariş={r['order']} {r['amount']} aşama={r['stage']} "
              f"tur={r['turns']} itiraz={r['objections']} iz={r['traces']}")
    print(f"süre {time.time() - started:.0f} sn | istek {client.request_count} | 429 {client.throttle_count} | "
          f"claude çağrı {getattr(understander, 'calls', 0)} başarısız {getattr(understander, 'failures', 0)}")
    await client.aclose()
    store.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    par = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    asyncio.run(main(n, par, sys.argv[3:]))
