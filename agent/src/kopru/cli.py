"""Komut satırı girişi.

    kopru doctor            Ayarları ve çevrimdışı kilidin durumunu gösterir. Ağa çıkmaz.
    kopru run --lead ID     Tek lead için yolculuğu çalıştırır (hedefli mod).
    kopru run --all         Uygun tüm lead'lere ulaşır (otomatik mod).
    kopru run --recover     Yeniden başlatma sonrası yarım kalan işleri tamamlar.

``run`` gerçek sandbox'a bağlanır ve bu yüzden çevrimdışı kilit açıkken ÇALIŞMAZ.
Kilidi açmak için ``.env`` dosyasında ``KOPRU_ALLOW_REAL_SANDBOX=1`` ve ``SANDBOX_API_KEY``
gerekir. Çevrimdışı deneme için: ``python evals/transcript.py lead_014``.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from .config import REAL_BASE_URL, REAL_SANDBOX_HOST, Settings
from .sandbox.errors import EgressBlocked, OfflineLockError


def _doctor(settings: Settings) -> int:
    locked = not (settings.allow_real_sandbox and settings.sandbox_api_key)
    lock_text = "AÇIK (gerçek sandbox'a istek atılamaz)" if locked else "kapalı"
    print("Köprü durum özeti")
    print(f"  sandbox adresi      : {settings.sandbox_base_url}")
    print(f"  API anahtarı        : {'tanımlı' if settings.sandbox_api_key else 'YOK'}")
    print(f"  çevrimdışı kilit    : {lock_text}")
    print(f"  çalışma modu        : {settings.mode}")
    llm = settings.llm_backend
    if llm == "claude":
        llm += f" ({settings.llm_model}, effort {settings.llm_effort}, anahtar {'tanımlı' if settings.llm_api_key else 'YOK: kurallara düşülür'})"
    print(f"  LLM arka ucu        : {llm}")
    print(f"  yerel depo          : {settings.db_path}")
    if locked:
        print("\nGerçek sandbox'a bağlanmak için .env dosyasında şunlar gerekir:")
        print(f"  SANDBOX_API_BASE_URL={REAL_BASE_URL}")
        print("  SANDBOX_API_KEY=...        (sitedeki Developer Workspace'ten; sohbete yapıştırmayın)")
        print("  KOPRU_ALLOW_REAL_SANDBOX=1 (bilinçli bir karar olarak)")
    return 0


async def _run(settings: Settings, args: argparse.Namespace) -> int:
    from .runtime.agent import Agent
    from .runtime.store import Store
    from .sandbox.client import SandboxClient

    client = SandboxClient(settings)  # kilit açıksa burada OfflineLockError fırlatır
    store = Store(settings.db_path)
    from .llm.claude import make_understander

    agent = Agent(client, store, settings, understander=make_understander(settings))
    try:
        if args.recover:
            print(f"{await agent.recover()} lead yeniden kontrol edildi.")
        elif args.all:
            report = await agent.run_all()
            print(f"temas başlatılan: {len(report['started'])}, atlanan: {len(report['skipped'])}")
        elif args.lead:
            ctx = await agent.run_lead(args.lead, scenario_id=args.scenario)
            print(f"{ctx.lead_id}: aşama={ctx.crm_stage}, sipariş={(ctx.order or {}).get('order_id')}")
        else:
            print("Bir hedef verin: --lead ID, --all veya --recover")
            return 2
    finally:
        await client.aclose()
        store.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kopru", description="Köprü: Global Connect satış ajanı (yalnızca sandbox)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="ayarları ve çevrimdışı kilidi gösterir; ağa çıkmaz")
    run = sub.add_parser("run", help="ajanı gerçek sandbox'a karşı çalıştırır (kilit kapalıysa)")
    run.add_argument("--lead")
    run.add_argument("--scenario")
    run.add_argument("--all", action="store_true")
    run.add_argument("--recover", action="store_true")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.command == "doctor":
        return _doctor(settings)
    try:
        return asyncio.run(_run(settings, args))
    except OfflineLockError as err:
        print(f"Çevrimdışı kilit: {err}")
        print("Bu komut gerçek sandbox'a bağlanır. Çevrimdışı deneme için: python evals/transcript.py lead_014")
        return 3
    except EgressBlocked as err:
        print(f"İzin verilmeyen adres: {err} (yalnızca {REAL_SANDBOX_HOST} kullanılabilir)")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
