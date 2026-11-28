"""Sesli oturum başlatmayı TEK istekle dener ve hatanın ayrıntısını gösterir. Kullanım: python evals/live_voice_probe.py lead_014"""

import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "evals")]

from live_run import settings  # noqa: E402
from kopru.sandbox import SandboxClient, SandboxError  # noqa: E402


async def main(lead_id: str) -> None:
    client = SandboxClient(settings())
    try:
        sim = await client.start_simulation(lead_id, key=f"probe-{lead_id}-{int(time.time())}")
        print("AÇILDI:", sim)
        print("kapatılıyor:", await client.end_simulation(sim["simulation_id"], "follow_up_requested",
                                                           key=f"probe-end-{sim['simulation_id']}"))
    except SandboxError as err:
        print("hata:", err.status, err.code, "|", err.message, "|", err.details, "|", err.request_id)
    finally:
        await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1]))
