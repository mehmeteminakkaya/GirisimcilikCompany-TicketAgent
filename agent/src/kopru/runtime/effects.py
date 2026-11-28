"""Giden kutusu: her yan etki bir kez gerçekleşir (plan/EK-A, A4 ve A9).

Sıra: (1) anahtar ve gövde diske yazılır, (2) istek atılır, (3) sonuç kaydedilir.
Süreç (1) ile (3) arasında ölürse, yeniden başlatıldığında aynı anahtar ve KAYITLI
gövdeyle tekrar denenir; sunucu çifti reddeder. LLM'in ürettiği metin bu yüzden
yeniden üretilmez, kayıttan okunur.
"""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from ..sandbox.errors import SandboxError
from .store import Store


class Effects:
    def __init__(self, store: Store) -> None:
        self.store = store

    def already_done(self, key: str) -> Any | None:
        row = self.store.outbox_get(key)
        if row is not None and row["status"] == "done":
            return json.loads(row["response"])
        return None

    async def run(
        self,
        key: str,
        lead_id: str | None,
        kind: str,
        payload: dict[str, Any],
        call: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        row = self.store.outbox_get(key)
        if row is not None and row["status"] == "done":
            return json.loads(row["response"])
        if row is not None and row["status"] == "pending":
            payload = json.loads(row["payload"])  # sonucu bilinmeyen deneme: aynı gövde
        else:
            self.store.outbox_put(key, lead_id, kind, payload)
        self.store.outbox_attempt(key)
        try:
            result = await call(payload)
        except SandboxError as err:
            # Sunucu kesin olarak reddetti ve hatayı saklamadı: kayıt serbest bırakılır.
            self.store.outbox_rejected(key, err.code)
            self.store.trace("effect_rejected", lead_id, {"key": key, "effect": kind, "code": err.code,
                                                          "request_id": err.request_id})
            raise
        self.store.outbox_done(key, result)
        self.store.trace("effect", lead_id, {"key": key, "effect": kind})
        return result
