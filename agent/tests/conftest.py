"""Ortak test düzeneği.

GÜVENLİK: Testler hiçbir zaman gerçek ağa çıkamaz. Aşağıdaki ``no_network`` düzeneği
her testte soket bağlantısını engeller; sahte sandbox bellek içinde çalıştığı için
buna ihtiyaç duymaz. Yanlışlıkla gerçek bir adrese istek atan test hata verir.
"""

from __future__ import annotations

import socket

import pytest

from fake_sandbox import DIALECTS, FakeSandbox
from kopru.config import Settings
from kopru.sandbox import SandboxClient


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    original = socket.socket.connect

    def guarded(self: socket.socket, address: object, *args: object) -> object:
        # Olay döngüsünün kendi iç soket çifti yalnızca yerel döngü adresini kullanır.
        host = address[0] if isinstance(address, tuple) else address
        if host in ("127.0.0.1", "::1", "localhost"):
            return original(self, address, *args)
        raise RuntimeError(f"Testlerde gerçek ağ bağlantısı yasak: {address!r}")

    monkeypatch.setattr(socket.socket, "connect", guarded)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(params=DIALECTS)
def fake(request: pytest.FixtureRequest) -> FakeSandbox:
    """Sahte sandbox. Bu düzeneği kullanan her test iki yanıt biçiminde de ("site" ve "docs") koşar:
    gerçek API hangisini kullanırsa kullansın ajanın davranışı aynı kalmalıdır."""
    return FakeSandbox(dialect=request.param)


@pytest.fixture
def settings() -> Settings:
    return Settings(db_path=":memory:")


async def _no_sleep(_: float) -> None:
    return None


@pytest.fixture
async def client(fake: FakeSandbox, settings: Settings):
    c = SandboxClient(settings, transport=fake.transport(), sleep=_no_sleep)
    yield c
    await c.aclose()
