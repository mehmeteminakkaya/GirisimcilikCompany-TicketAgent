"""Gerçek sandbox'ın olay günlüğünü baştan okur (TEK okuma isteği) ve seçilen türleri gösterir.

Kullanım: python evals/live_events.py customer. eligibility. order.
"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "evals")]

from live_run import OUT, settings  # noqa: E402
from kopru.sandbox import SandboxClient  # noqa: E402


async def main(prefixes: list[str]) -> None:
    client = SandboxClient(settings())
    try:
        resp = await client._request("GET", "events", params={"limit": 200})
        OUT.mkdir(exist_ok=True)
        (OUT / "events_full.json").write_text(json.dumps(resp.data, ensure_ascii=False, indent=1), encoding="utf-8")
        for e in resp.data.get("data", []):
            kind = e.get("event_type") or e.get("type") or ""
            if any(kind.startswith(p) for p in prefixes):
                print(json.dumps(e, ensure_ascii=False))
        print("toplam:", len(resp.data.get("data", [])), "| imleç:", resp.data.get("next_cursor"), "| anahtarlar:",
              sorted({k for e in resp.data.get("data", []) for k in e}))
    finally:
        await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1:] or ["customer."]))
