"""Deterministik Idempotency-Key türetimi (plan/EK-A, A4).

Kural: anahtar hiçbir zaman rastgele değildir; mantıksal adımdan türetilir.
Böylece çökme sonrası yeniden deneme aynı anahtarı üretir ve sunucu çifti reddeder.
"""

from __future__ import annotations

import hashlib
import re

_MAX = 255
_SAFE = re.compile(r"[^A-Za-z0-9_.\-]")


def _part(value: object) -> str:
    text = "yok" if value is None or value == "" else str(value)
    return _SAFE.sub("_", text)


def make_key(prefix: str, *parts: object) -> str:
    key = ":".join([prefix, *(_part(p) for p in parts)])
    if len(key) <= _MAX:
        return key
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
    return f"{key[: _MAX - 33]}:{digest}"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def quote_key(run: str, lead: str, tier: str, qty: int, code: str | None, bizver: object, gen: int) -> str:
    return make_key("q", run, lead, tier, qty, code, bizver, gen)


def hold_key(quote_id: str, gen: int = 0) -> str:
    """``gen``, aynı quote için kaçıncı hold denemesi olduğunu gösterir (süresi dolan hold'dan sonra artar)."""
    return make_key("h", quote_id, gen)


def confirm_key(quote_id: str, hold_id: str) -> str:
    return make_key("o", quote_id, hold_id)


def cancel_key(order_id: str) -> str:
    return make_key("c", order_id)


def release_key(hold_id: str) -> str:
    return make_key("rel", hold_id)


def eligibility_key(run: str, lead: str, tier: str) -> str:
    return make_key("e", run, lead, tier)


def matchmaking_key(run: str, lead: str, slot: str) -> str:
    return make_key("mm", run, lead, slot)


def sim_start_key(run: str, lead: str, n: int) -> str:
    return make_key("sim", run, lead, n)


def turn_key(simulation_id: str, k: int) -> str:
    return make_key("turn", simulation_id, k)


def sim_end_key(simulation_id: str) -> str:
    return make_key("end", simulation_id)


def reply_key(run: str, lead: str, channel: str, inbound_id: str) -> str:
    return make_key("msg", run, lead, channel, "re", inbound_id)


def proactive_key(run: str, lead: str, channel: str, purpose: str, ref: object) -> str:
    return make_key("msg", run, lead, channel, purpose, ref)


def patch_key(run: str, lead: str, content_digest: str) -> str:
    return make_key("p", run, lead, content_digest)


def activity_key(run: str, lead: str, kind: str, ref: object) -> str:
    return make_key("a", run, lead, kind, ref)
