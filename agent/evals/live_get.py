"""GERÇEK sandbox'tan yalnızca OKUR (GET). Yanıtı .kesif/ altına yazar, biçimini basar.

    python evals/live_get.py leads state openapi
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "evals")]

from kopru.sandbox import SandboxClient  # noqa: E402
from live_run import OUT, settings, shape  # noqa: E402


async def main(names: list[str]) -> None:
    OUT.mkdir(exist_ok=True)
    client = SandboxClient(settings())
    try:
        run = (await client._request("GET", "runs/current")).data
        paths = {"leads": "leads", "state": f"runs/{run['run_id']}/state", "openapi": "openapi.json",
                 "audit": f"runs/{run['run_id']}/audit"}
        for name in names:
            path = paths.get(name, name)
            try:
                resp = await client._request("GET", path)
            except Exception as err:  # noqa: BLE001
                print(f"\n## {name}: HATA {type(err).__name__}: {str(err)[:300]}")
                continue
            file = OUT / f"get_{name.replace('/', '_')}.json"
            file.write_text(json.dumps(resp.data, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"\n## {name} ({resp.status}) -> {file.name}: {shape(resp.data)[:1500]}")
    finally:
        print("\nistek:", client.request_count, "| hız sınırı:", client.rate_headers)
        await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    asyncio.run(main(sys.argv[1:]))
