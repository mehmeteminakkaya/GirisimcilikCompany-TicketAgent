"""Bir senaryoyu sahte sandbox'ta çalıştırıp konuşma dökümünü yazdırır (çevrimdışı).

Kullanım:
    python evals/transcript.py lead_014 objections=investor_guarantee,travel_cost buy_channel=whatsapp wants_email_program=1
    python evals/transcript.py lead_004 dialect=docs

Gerçek sandbox'a hiçbir istek atılmaz.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from fake_sandbox import BuyerScript, FakeSandbox, ScriptedCustomer  # noqa: E402
from kopru.config import Settings  # noqa: E402
from kopru.runtime.agent import Agent  # noqa: E402
from kopru.runtime.store import Store  # noqa: E402
from kopru.sandbox import SandboxClient  # noqa: E402


def parse_script(args: list[str]) -> BuyerScript:
    kwargs: dict[str, object] = {}
    for arg in args:
        key, _, value = arg.partition("=")
        if key == "objections":
            kwargs[key] = tuple(v for v in value.split(",") if v)
        elif value.isdigit():
            current = getattr(BuyerScript(), key)
            kwargs[key] = bool(int(value)) if isinstance(current, bool) else int(value)
        else:
            kwargs[key] = value
    return BuyerScript(**kwargs)  # type: ignore[arg-type]


async def run(lead_id: str, script: BuyerScript, lead_overrides: dict[str, object] | None = None,
              dialect: str = "site") -> None:
    async def no_sleep(_: float) -> None:
        return None

    fake = FakeSandbox(dialect=dialect)
    fake.leads[lead_id].update(lead_overrides or {})
    customer = ScriptedCustomer(script)
    fake.set_customer(lead_id, customer)
    store = Store(":memory:")
    client = SandboxClient(Settings(), transport=fake.transport(), sleep=no_sleep)
    agent = Agent(client, store, Settings(mode="targeted"))
    await agent.run_lead(lead_id)
    for channel, speaker, text in customer.transcript:
        who = "KÖPRÜ  " if speaker == "agent" else "MÜŞTERİ"
        print(f"[{channel:8}] {who}: {text}\n")
    lead = fake.leads[lead_id]
    print("--- son durum ---")
    print("aşama:", lead["deal_stage"], "| sonraki adım:", lead["next_action"])
    print("siparişler:", [(o["order_id"], o["state"], o["amount_usd"]) for o in fake.orders.values()])
    print("oturumlar:", [(s["simulation_id"], s["disposition"]) for s in fake.sims.values()])
    print("engellenen temas:", fake.audit)
    blocks = store.traces(kind="verifier_block")
    print("doğrulayıcı engeli:", [(b["moves"], b["violations"], b["text"]) for b in blocks])
    print("istek sayısı:", len(fake.requests))
    await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    lead = sys.argv[1] if len(sys.argv) > 1 else "lead_014"
    rest = sys.argv[2:]
    # "dialect=docs": sahte sandbox yanıtlarını API dokümanındaki alan adlarıyla üretir (varsayılan: site).
    dialect = next((a.partition("=")[2] for a in rest if a.startswith("dialect=")), "site")
    asyncio.run(run(lead, parse_script([a for a in rest if not a.startswith("dialect=")]), dialect=dialect))
