"""Sandbox hata türleri. Kodlar site/07-api-docs.md içindeki tabloyla aynıdır."""

from __future__ import annotations

from typing import Any

# API dokümanında "retryable: yes" olan kodlar.
RETRYABLE_CODES = frozenset(
    {
        "IDEMPOTENCY_IN_PROGRESS",
        "RATE_LIMITED",
        "TEAM_BUSY",
        "INTERNAL_ERROR",
        "TEMPORARILY_OVERLOADED",
        "UNAVAILABLE",
    }
)

# Lead'in o kanaldan artık aranmaması gerektiğini söyleyen kodlar.
CONSENT_CODES = frozenset({"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"})


class SandboxError(Exception):
    """Sunucunun döndürdüğü yapılandırılmış hata."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str = "",
        details: Any = None,
        request_id: str | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.request_id = request_id
        self.retryable = retryable

    @property
    def is_consent(self) -> bool:
        return self.code in CONSENT_CODES


class SandboxUnavailable(Exception):
    """Yeniden denemeler tükendi: ağ hatası, zaman aşımı veya süren 5xx/429.

    Bu durumda isteğin sunucuda işlenip işlenmediği BİLİNMEZ. Çağıran taraf
    aynı Idempotency-Key ile tekrar denemeli veya okuma ile mutabakat yapmalıdır.
    """

    def __init__(self, message: str, last_error: Exception | None = None) -> None:
        super().__init__(message)
        self.last_error = last_error


class OfflineLockError(RuntimeError):
    """Çevrimdışı kilit açıkken gerçek sandbox'a bağlanma girişimi."""


class EgressBlocked(RuntimeError):
    """İzin verilmeyen bir host'a istek girişimi (tek host kuralı)."""
