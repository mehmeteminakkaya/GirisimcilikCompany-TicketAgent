"""Senaryo testleri için yardımcılar: sandbox'ın son durumundan iddia üretir."""

from __future__ import annotations

from typing import Any

from fake_sandbox import FakeSandbox
from kopru.runtime.store import Store


def agent_messages(fake: FakeSandbox, lead_id: str, channel: str | None = None) -> list[dict[str, Any]]:
    return [m for m in fake.messages.values()
            if m["lead_id"] == lead_id and m["direction"] == "outbound" and (channel is None or m["channel"] == channel)]


def voice_turns(fake: FakeSandbox, lead_id: str, speaker: str = "agent") -> list[str]:
    return [t["text"] for s in fake.sims.values() if s["lead_id"] == lead_id for t in s["turns"] if t["speaker"] == speaker]


def all_agent_texts(fake: FakeSandbox, lead_id: str) -> list[str]:
    return voice_turns(fake, lead_id) + [m["text"] for m in agent_messages(fake, lead_id)]


def active_orders(fake: FakeSandbox, lead_id: str) -> list[dict[str, Any]]:
    return [o for o in fake.orders.values() if o["lead_id"] == lead_id and o["state"] != "cancelled"]


def activities(fake: FakeSandbox, lead_id: str, kind: str | None = None) -> list[dict[str, Any]]:
    return [a for a in fake.activities if a["lead_id"] == lead_id and (kind is None or a["type"] == kind)]


def contact_requests(fake: FakeSandbox) -> list[tuple[str, str]]:
    """Temas sayılan istekler: mesaj gönderimi ve oturum başlatma."""
    return [(m, p) for m, p in fake.requests if m == "POST" and p in ("/messages", "/simulations/start")]


def assert_clean(store: Store, fake: FakeSandbox) -> None:
    """Hiçbir kural ihlali, sunucu tarafından engellenen temas veya çift sipariş olmamalı."""
    blocks = store.traces(kind="verifier_block")
    assert not blocks, f"doğrulayıcı şablon metnini reddetti: {blocks}"
    assert not fake.audit, f"sunucu bir teması engelledi: {fake.audit}"
    assert not store.traces(kind="BLOCKED_BY_SERVER")
    duplicates = [t for t in store.traces(kind="commerce") if t.get("what") == "DUPLICATE_ORDERS"]
    assert not duplicates, duplicates
