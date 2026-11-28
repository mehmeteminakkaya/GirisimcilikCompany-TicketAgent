"""Gerçek sandbox'a TEK bir okuma isteği atar: GET /me. Hiçbir şeyi değiştirmez; yeniden deneme yapmaz.

Kullanım: python evals/probe_me.py
Çevrimdışı kilit yalnızca bu komutun süreci için açılır; .env dosyasındaki ayar değişmez.
"""

from __future__ import annotations

import asyncio
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from kopru.config import Settings  # noqa: E402
from kopru.sandbox import client as client_module  # noqa: E402
from kopru.sandbox import SandboxClient, SandboxError, SandboxUnavailable  # noqa: E402


async def main() -> None:
    settings = replace(Settings.from_env(env={**os.environ}, env_file=ROOT / ".env"), allow_real_sandbox=True)
    client_module.CLASSES["read"] = client_module.CallClass(15.0, 1)  # tek deneme
    client = SandboxClient(settings)
    try:
        resp = await client._request("GET", "me")
        print("durum:", resp.status)
        print("yanıt:", resp.data)
    except SandboxError as err:
        print("hata:", err.status, err.code, err.message)
    except SandboxUnavailable as err:
        print("ulaşılamadı:", err)
    finally:
        print("istek sayısı:", client.request_count)
        print("iş sürümü:", client.business_version)
        print("hız sınırı başlıkları:", client.rate_headers)
        await client.aclose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    asyncio.run(main())
