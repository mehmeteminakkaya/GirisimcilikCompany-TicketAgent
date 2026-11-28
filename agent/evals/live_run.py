"""GERÇEK sandbox'a karşı çalıştırma. Yalnızca kullanıcının açık onayıyla kullanılır.

    python evals/live_run.py preflight lead_002     # yalnızca okur (yaklaşık 10 istek), yanıtları .kesif/ altına yazar
    python evals/live_run.py run lead_002 sc_01     # ajanı bu lead için çalıştırır (arama, mesaj, sipariş olabilir)

Çevrimdışı kilit yalnızca bu komutun süreci için açılır; .env dosyasındaki ayar değişmez.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import traceback
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from kopru.config import Settings  # noqa: E402
from kopru.llm.claude import make_understander  # noqa: E402
from kopru.llm.writer import make_writer  # noqa: E402
from kopru.runtime.agent import Agent  # noqa: E402
from kopru.runtime.store import Store  # noqa: E402
from kopru.sandbox import SandboxClient, normalize  # noqa: E402

OUT = ROOT / ".kesif"


def settings() -> Settings:
    base = Settings.from_env(env={**os.environ}, env_file=ROOT / ".env")
    return replace(base, allow_real_sandbox=True, db_path=str(ROOT / "kopru_live.sqlite"), poll_seconds=3.0, idle_polls=8)


def shape(value, depth=0):
    if isinstance(value, dict):
        return "{" + ", ".join(f"{k}: {shape(v, depth + 1) if depth < 2 else type(v).__name__}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return f"[{len(value)} x {shape(value[0], depth + 1) if value else '?'}]"
    return type(value).__name__


async def preflight(lead_id: str) -> None:
    OUT.mkdir(exist_ok=True)
    client = SandboxClient(settings())
    try:
        for name, path, params in (
            ("run", "runs/current", {}), ("event", "event", {}), ("tickets", "tickets", {}),
            ("campaigns", "campaigns", {}), ("agenda", "agenda", {}), ("slots", "meeting-slots", {}),
            ("faq", "faq", {}), ("policies", "policies", {}), ("lead", f"leads/{lead_id}", {}),
            ("events", "events", {"limit": 5}), ("orders", "orders", {"lead_id": lead_id}),
        ):
            resp = await client._request("GET", path, params=params)
            (OUT / f"{name}.json").write_text(json.dumps(resp.data, ensure_ascii=False, indent=1), encoding="utf-8")
            extra = f" etag={resp.etag}" if resp.etag else ""
            print(f"\n## {name} ({resp.status}{extra}): {shape(resp.data)[:900]}")
            if name == "run":
                print("   =", json.dumps(resp.data, ensure_ascii=False)[:600])
            if name == "lead":
                n = normalize.lead(resp.data)
                print("   kanonik:", {k: n.get(k) for k in ("lead_id", "name", "city", "country_code", "segment",
                      "interested_tier_id", "language", "deal_stage", "permissions", "key_objection_type", "version")})
    finally:
        print("\nistek:", client.request_count, "| hız sınırı:", client.rate_headers, "| iş sürümü:", client.business_version)
        await client.aclose()


async def run(lead_id: str, scenario: str | None) -> None:
    cfg = settings()
    client, store = SandboxClient(cfg), Store(cfg.db_path)
    understander = make_understander(cfg)
    if scenario == "--resume":
        # Olay günlüğü baştan okunur: daha önce yanlış yorumlanmış olaylar yeni kodla yeniden değerlendirilir.
        # Gönderilmiş mesajlar giden kutusunda kayıtlı olduğu için yeniden gönderilmez.
        store.db.execute("DELETE FROM events_seen")
        store.db.execute("DELETE FROM meta")
        store.db.commit()
    agent = Agent(client, store, cfg, understander=understander, writer=make_writer(cfg))  # varsayılan: kapalı
    started = time.time()
    try:
        if scenario == "--resume":
            await agent.recover()
        elif scenario == "--whatsapp":
            # Tek seferlik: görüşme sonrası WhatsApp özetini gönderir ve yanıtları işler.
            from kopru.domain import keys

            await agent.sync_run()
            ctx = await agent.load_ctx(lead_id)
            if ctx.goal_source == "customer" and ctx.goal and "gönderin" in ctx.goal:
                ctx.goal = ctx.goal_source = None  # yanlış kaydedilmiş hedef temizlenir
            await agent._send(ctx, "whatsapp", agent.engine.recap(ctx, "whatsapp"),
                              keys.proactive_key(agent.run_key, lead_id, "whatsapp", "ozet", "takip"))
            await agent._sync_crm(ctx)
            agent.save_ctx(ctx)
            agent._targets[lead_id] = None
            await agent.run_until_idle()
        else:
            ctx = await agent.run_lead(lead_id, scenario_id=scenario)
    except BaseException:
        traceback.print_exc()
        ctx = None
    finally:
        data = store.load_ctx(lead_id) or {}
        print("\n===== KONUŞMA =====")
        for turn in data.get("transcript", []):
            who = "KÖPRÜ  " if turn["speaker"] == "agent" else "MÜŞTERİ"
            print(f"[{turn['channel']:8}] {who}: {turn['text']}\n")
        print("===== SON DURUM =====")
        print("aşama:", data.get("crm_stage"), "| bilet:", data.get("tier_id"), "| sipariş:", data.get("order"))
        print("quote:", {k: (data.get("quote") or {}).get(k) for k in ("quote_id", "final_price_usd", "campaign_code", "state")})
        print("uygunluk:", data.get("eligibility"), "| bastırma:", data.get("suppressed"), "| devir:", data.get("handoff"))
        for kind in ("verifier_block", "safe_fallback", "voice_failed", "voice_turn_failed", "voice_end_failed",
                     "crm_failed", "crm_field_rejected", "activity_failed", "BLOCKED_BY_SERVER", "contact_skipped",
                     "repeat_avoided", "ack", "ack_rejected"):
            rows = store.traces(kind=kind)
            if rows:
                print(f"iz[{kind}]:", json.dumps(rows, ensure_ascii=False)[:700])
        commerce = [t for t in store.traces(kind="commerce") if t.get("what") not in ("quote", "hold", "order")]
        if commerce:
            print("iz[ticaret]:", json.dumps(commerce, ensure_ascii=False)[:700])
        print(f"süre: {time.time() - started:.0f} sn | sandbox isteği: {client.request_count} | 429: {client.throttle_count} "
              f"| hız sınırı: {client.rate_headers}")
        print("claude: çağrı", getattr(understander, "calls", 0), "| başarısız", getattr(understander, "failures", 0),
              "| son hata", getattr(understander, "last_error", None), "| token",
              getattr(understander, "input_tokens", 0), "+", getattr(understander, "output_tokens", 0))
        await client.aclose()
        store.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if len(sys.argv) < 3 or sys.argv[1] not in ("preflight", "run"):
        sys.exit(__doc__)
    if sys.argv[1] == "preflight":
        asyncio.run(preflight(sys.argv[2]))
    else:
        asyncio.run(run(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
