"""Ayarlar ve çevrimdışı kilit.

Varsayılan durumda ajan gerçek sandbox'a istek ATAMAZ. Gerçek sandbox'a
bağlanmak için iki koşul birlikte gerekir:

1. ``KOPRU_ALLOW_REAL_SANDBOX=1`` ortam değişkeni (bilinçli bir karar),
2. ``SANDBOX_API_KEY`` değerinin dolu olması.

Bu ikisi yoksa istemci, sahte sandbox dışındaki her adrese karşı
``OfflineLockError`` fırlatır. Bkz. plan/EK-A-api-akislari.md, A11.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

REAL_SANDBOX_HOST = "hackathon.girisimciler.co"
FAKE_SANDBOX_HOST = "fake.sandbox.test"
FAKE_BASE_URL = f"http://{FAKE_SANDBOX_HOST}/api/v1"
REAL_BASE_URL = f"https://{REAL_SANDBOX_HOST}/api/v1"

MODES = ("targeted", "triggered", "autopilot", "dry")


def load_env_file(path: str | Path) -> dict[str, str]:
    """Basit ``KEY=VALUE`` okuyucu. Dosya yoksa boş sözlük döner."""
    p = Path(path)
    out: dict[str, str] = {}
    if not p.is_file():
        return out
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "evet", "on"}


@dataclass(frozen=True)
class Settings:
    sandbox_base_url: str = FAKE_BASE_URL
    sandbox_api_key: str = ""
    allow_real_sandbox: bool = False
    mode: str = "targeted"
    max_parallel_leads: int = 4
    db_path: str = "kopru.sqlite"
    # LLM arka ucu: "rules" (kural + şablon, çevrimdışı) veya "claude".
    llm_backend: str = "rules"
    llm_model: str = "claude-fable-5-2"  # ölçümlerin yapıldığı model (docs/KANIT.md)
    llm_effort: str = "medium"
    llm_api_key: str = ""
    # "openai" arka ucu için (DeepSeek, GPT-4.1 vb. OpenAI uyumlu API'ler): adres ve anahtar.
    llm_base_url: str = "https://api.deepseek.com"
    llm_compat_key: str = ""
    # Yanıtı modele toparlatan isteğe bağlı katman (llm/writer.py). Varsayılan kapalı: şablon olduğu gibi gider.
    llm_writer: bool = False
    # Ses oturumu bütçeleri (plan/EK-A, F4).
    voice_max_agent_turns: int = 12
    voice_turn_soft_seconds: float = 15.0
    voice_turn_hard_seconds: float = 40.0
    # Dokunuş sınırları (plan/EK-B, B4).
    max_unanswered_per_channel: int = 1
    max_unanswered_total: int = 3
    # Müşteri yazdıkça yanıt veririz, ama satışta ilerleme (yer ayırma, sipariş, opt-out) olmadan bir kanalda
    # art arda en fazla bu kadar yanıt gider; sonra konu bir kez ekibe bağlanır ve ajan o kanalda susar.
    max_replies_without_progress: int = 8
    # Olay yoklaması: gerçek sandbox'ta müşteri yanıtı gecikmeli gelir; yoklamalar arasında beklenir ve
    # art arda ``idle_polls`` boş yoklamadan sonra durulur. Sahte sandbox'ta bekleme gerekmez.
    poll_seconds: float = 0.0
    idle_polls: int = 2

    @classmethod
    def from_env(
        cls, env: Mapping[str, str] | None = None, env_file: str | Path | None = ".env"
    ) -> "Settings":
        merged: dict[str, str] = {}
        if env_file:
            merged.update(load_env_file(env_file))
        merged.update(dict(os.environ if env is None else env))
        mode = merged.get("KOPRU_MODE", "targeted")
        if mode not in MODES:
            raise ValueError(f"KOPRU_MODE geçersiz: {mode!r}; seçenekler: {MODES}")
        return cls(
            sandbox_base_url=merged.get("SANDBOX_API_BASE_URL", FAKE_BASE_URL),
            sandbox_api_key=merged.get("SANDBOX_API_KEY", ""),
            allow_real_sandbox=_truthy(merged.get("KOPRU_ALLOW_REAL_SANDBOX")),
            mode=mode,
            max_parallel_leads=int(merged.get("KOPRU_MAX_PARALLEL_LEADS", "4")),
            db_path=merged.get("KOPRU_DB_PATH", "kopru.sqlite"),
            llm_backend=merged.get("KOPRU_LLM_BACKEND", "rules"),
            llm_model=merged.get("KOPRU_LLM_MODEL", "claude-fable-5-2"),
            llm_effort=merged.get("KOPRU_LLM_EFFORT", "medium"),
            llm_api_key=merged.get("ANTHROPIC_API_KEY", ""),
            llm_base_url=merged.get("KOPRU_LLM_BASE_URL", "https://api.deepseek.com"),
            llm_compat_key=merged.get("KOPRU_LLM_API_KEY", ""),
            llm_writer=_truthy(merged.get("KOPRU_LLM_WRITER")),
        )
