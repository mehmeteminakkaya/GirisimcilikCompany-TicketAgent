"""Canlı koşunun yerel kayıtlarını gösterir (ağa çıkmaz). Kullanım: python evals/live_trace.py"""

import json
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(Path(__file__).resolve().parent.parent / "kopru_live.sqlite")
db.row_factory = sqlite3.Row
print("olaylar:", [tuple(r)[2:5] for r in db.execute("select * from events_seen order by 3")])
for r in db.execute("select * from trace order by rowid"):
    row = dict(r)
    d = json.loads(row["data"])
    kind = row["kind"]
    if kind == "understand":
        u = d["u"]
        print("ANLA |", d["text"][:60], "| bekleyen:", (d["pending"] or {}).get("type"), "| purchase:", u["purchase"],
              "| thanks:", u["thanks"], "| sorular:", u["questions"], "| itiraz:", u["objections"])
    elif kind == "reply":
        print("YANIT |", d["channel"], d["moves"])
    elif kind not in ("run",):
        print(kind.upper(), "|", json.dumps(d, ensure_ascii=False)[:300])
print("giden kutusu:", [(r["kind"], r["status"]) for r in db.execute("select kind, status from outbox order by rowid")])
