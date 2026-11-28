"""Sabit sözlü bir müşteriyle konuşmayı çevrimdışı koşturur ve dökümünü basar (kural tabanlı anlayıcı).

    python evals/replay.py lead_015 "Investor Pass istiyorum, yatırımcıyım." "Fiyat ne kadar?"
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from fake_sandbox import FakeSandbox  # noqa: E402
from fake_sandbox.customers import CustomerReply  # noqa: E402
from kopru.config import Settings  # noqa: E402
from kopru.runtime.agent import Agent  # noqa: E402
from kopru.runtime.store import Store  # noqa: E402
from kopru.sandbox import SandboxClient  # noqa: E402


class Replay:
    script = None

    def __init__(self, lines: list[str]) -> None:
        self.lines, self.i = lines, 0

    def _next(self, channel: str) -> CustomerReply:
        if self.i >= len(self.lines):
            return CustomerReply(silent=True)
        self.i += 1
        print(f"[{channel:8}] MÜŞTERİ: {self.lines[self.i - 1]}\n")
        return CustomerReply(self.lines[self.i - 1])

    def first_voice_turn(self) -> str:
        return self._next("voice").text

    def reply(self, agent_text, channel, view):  # noqa: ANN001
        print(f"[{channel:8}] KÖPRÜ  : {agent_text}\n")
        return self._next(channel)


async def main(lead_id: str, lines: list[str]) -> None:
    async def no_sleep(_: float) -> None:
        return None

    fake = FakeSandbox(dialect="lean")
    fake.set_customer(lead_id, Replay(lines))
    client, store = SandboxClient(Settings(), transport=fake.transport(), sleep=no_sleep), Store(":memory:")
    await Agent(client, store, Settings(mode="targeted")).run_lead(lead_id)
    print("siparişler:", [(o["tier_id"], o["amount_usd"], o["state"]) for o in fake.orders.values()],
          "| aşama:", fake.leads[lead_id]["deal_stage"],
          "| görevler:", [a["summary"][:110] for a in fake.activities if a["type"] == "follow_up_task"])
    await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    asyncio.run(main(sys.argv[1], sys.argv[2:]))
