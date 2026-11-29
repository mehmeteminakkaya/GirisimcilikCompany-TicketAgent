"""Sandbox API istemcisi.

Özellikler (plan/EK-A, A3–A5 ve A11):
- Çevrimdışı kilit: açık izin olmadan gerçek sandbox'a bağlanılamaz.
- Tek host kuralı: yapılandırılan host dışındaki her istek reddedilir.
- Her yazma isteği Idempotency-Key taşır; yeniden deneme aynı anahtarla yapılır.
- Zaman aşımı, üstel bekleme, Retry-After'a uyum, uyarlanabilir eşzamanlılık, devre kesici.
- Geliştirme araçları (/dev/*, run sıfırlama) bu istemcide YOKTUR; yalnızca evals/ altındadır.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Mapping
from urllib.parse import urlsplit

import httpx

from ..config import FAKE_SANDBOX_HOST, REAL_SANDBOX_HOST, Settings
from . import normalize
from .errors import (
    RETRYABLE_CODES,
    EgressBlocked,
    OfflineLockError,
    SandboxError,
    SandboxUnavailable,
)


@dataclass(frozen=True)
class CallClass:
    """Bir çağrı sınıfının zaman aşımı ve deneme sayısı."""

    read_timeout: float
    attempts: int


CLASSES: dict[str, CallClass] = {
    "read": CallClass(15.0, 4),
    "write": CallClass(20.0, 5),
    "confirm": CallClass(30.0, 6),
    "voice": CallClass(75.0, 2),
}


@dataclass
class Resp:
    data: Any
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)

    @property
    def replayed(self) -> bool:
        return self.headers.get("idempotent-replayed", "").lower() == "true"

    @property
    def etag(self) -> str | None:
        # Gerçek sunucu sürümü `"1-gzip"` biçiminde döndürebiliyor; If-Match için yalnızca sürüm gerekir.
        value = self.headers.get("etag")
        if not value:
            return None
        return value.removeprefix("W/").strip('"').removesuffix("-gzip").removesuffix("-br") or None


class AdaptiveLimiter:
    """Eşzamanlı istek sınırı. 429 gelince yarıya iner, başarıyla yavaşça artar."""

    def __init__(self, maximum: int) -> None:
        self.maximum = max(1, maximum)
        self.limit = self.maximum
        self._inflight = 0
        self._successes = 0
        self._cond = asyncio.Condition()

    async def acquire(self) -> None:
        async with self._cond:
            await self._cond.wait_for(lambda: self._inflight < self.limit)
            self._inflight += 1

    async def release(self) -> None:
        async with self._cond:
            self._inflight -= 1
            self._cond.notify_all()

    def on_throttle(self) -> None:
        self.limit = max(1, self.limit // 2)
        self._successes = 0

    def on_success(self) -> None:
        self._successes += 1
        if self._successes >= 20 and self.limit < self.maximum:
            self.limit += 1
            self._successes = 0


class CircuitBreaker:
    """Art arda hata olursa bir süre çağrı yapmaz (plan/EK-A, A5)."""

    def __init__(self, threshold: int = 5, cooldown: float = 30.0, now: Callable[[], float] = time.monotonic) -> None:
        self.threshold = threshold
        self.cooldown = cooldown
        self._now = now
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if self._now() - self._opened_at >= self.cooldown:
            return False  # yarı açık: tek deneme serbest
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.threshold:
            self._opened_at = self._now()


class SandboxClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        now: Callable[[], float] = time.monotonic,
        rng: Callable[[], float] = random.random,
    ) -> None:
        parts = urlsplit(settings.sandbox_base_url)
        host = parts.hostname or ""
        is_fake = host == FAKE_SANDBOX_HOST
        if is_fake and transport is None:
            raise OfflineLockError(
                "Sahte sandbox adresi yalnızca bellek içi taşıyıcıyla kullanılabilir."
            )
        if not is_fake:
            if host != REAL_SANDBOX_HOST:
                raise EgressBlocked(f"İzin verilmeyen host: {host!r}")
            if not settings.allow_real_sandbox:
                raise OfflineLockError(
                    "Çevrimdışı kilit açık. Gerçek sandbox için KOPRU_ALLOW_REAL_SANDBOX=1 gerekir."
                )
            if not settings.sandbox_api_key:
                raise OfflineLockError("SANDBOX_API_KEY boş; gerçek sandbox'a bağlanılamaz.")
        self.is_fake = is_fake
        self._host = host
        self._base_path = parts.path.rstrip("/")
        self._origin = f"{parts.scheme}://{parts.netloc}"
        self._key = settings.sandbox_api_key or "sbx_team_fake"
        self._sleep = sleep
        self._rng = rng
        self._limiter = AdaptiveLimiter(max(2, settings.max_parallel_leads * 2))
        self._breakers = {name: CircuitBreaker(now=now) for name in CLASSES}
        self._http = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(20.0, connect=5.0))
        self.business_version: str | None = None
        self.rate_headers: dict[str, str] = {}
        self.request_count = 0
        self.throttle_count = 0
        self._run_id: str | None = None
        #: İş sürümü değişince çağrılır (bilgi bankasını yenilemek için).
        self.on_business_version_change: Callable[[str | None, str], None] | None = None

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ çekirdek

    def _url(self, path: str) -> str:
        if "://" in path:
            raise EgressBlocked("Mutlak URL kabul edilmez; yalnızca sandbox yolu verilebilir.")
        url = f"{self._origin}{self._base_path}/{path.lstrip('/')}"
        if urlsplit(url).hostname != self._host:
            raise EgressBlocked(f"İzin verilmeyen host: {url}")
        return url

    def _backoff(self, attempt: int) -> float:
        return min(8.0, 0.5 * (2**attempt)) * (0.5 + self._rng() / 2)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        key: str | None = None,
        if_match: str | None = None,
        klass: str = "read",
    ) -> Resp:
        if method != "GET" and key is None:
            raise ValueError(f"{method} {path}: Idempotency-Key zorunlu")
        spec = CLASSES[klass]
        breaker = self._breakers[klass]
        if breaker.is_open:
            raise SandboxUnavailable(f"Devre açık ({klass}); çağrı yapılmadı.")
        url = self._url(path)
        headers = {"Authorization": f"Bearer {self._key}", "Accept": "application/json"}
        if key is not None:
            headers["Idempotency-Key"] = key
        if if_match is not None:
            headers["If-Match"] = f'"{if_match}"'
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        last: Exception | None = None
        for attempt in range(spec.attempts):
            await self._limiter.acquire()
            try:
                self.request_count += 1
                response = await self._http.request(
                    method,
                    url,
                    params=clean_params or None,
                    json=json,
                    headers=headers,
                    timeout=httpx.Timeout(spec.read_timeout, connect=5.0),
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                # Yanıt kaybolmuş olabilir: aynı anahtarla tekrar denenir.
                last = exc
                breaker.record_failure()
                await self._limiter.release()
                if attempt + 1 < spec.attempts:
                    await self._sleep(self._backoff(attempt))
                continue
            await self._limiter.release()
            self._track_headers(response)
            if response.status_code < 400:
                breaker.record_success()
                self._limiter.on_success()
                return Resp(_json(response), response.status_code, _lower(response.headers))
            error = _to_error(response)
            if error.code in ("RATE_LIMITED", "TEAM_BUSY"):
                self.throttle_count += 1
                self._limiter.on_throttle()
            if error.retryable or error.code in RETRYABLE_CODES:
                last = error
                if response.status_code >= 500:
                    breaker.record_failure()
                if attempt + 1 < spec.attempts:
                    await self._sleep(_retry_after(response) or self._backoff(attempt))
                continue
            breaker.record_success()  # sunucu yanıt verdi; iş kuralı hatası arıza değildir
            raise error
        raise SandboxUnavailable(
            f"{method} {path}: {spec.attempts} denemede sonuç alınamadı", last_error=last
        )

    def _track_headers(self, response: httpx.Response) -> None:
        version = response.headers.get("x-business-version")
        if version and version != self.business_version:
            previous = self.business_version
            self.business_version = version
            if previous is not None and self.on_business_version_change:
                self.on_business_version_change(previous, version)
        for name, value in response.headers.items():
            if name.lower().startswith("x-ratelimit-"):
                self.rate_headers[name.lower()] = value

    async def _get(self, path: str, **params: Any) -> Any:
        return (await self._request("GET", path, params=params)).data

    async def _list_all(self, path: str, **params: Any) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        cursor: str | None = None
        for _ in range(100):  # sonsuz döngü güvenliği
            page = await self._get(path, **params, cursor=cursor, limit=params.get("limit", 200))
            if isinstance(page, list):
                return page
            items.extend(page.get("data", []))
            if not page.get("has_more") or not page.get("next_cursor"):
                break
            cursor = page["next_cursor"]
        return items

    # ------------------------------------------------------------------ kimlik ve run

    async def me(self) -> dict[str, Any]:
        return await self._get("me")

    async def run_current(self) -> dict[str, Any]:
        run = await self._get("runs/current")
        self._run_id = run.get("run_id") or self._run_id
        return run

    async def run_state(self, run_id: str) -> dict[str, Any]:
        return await self._get(f"runs/{run_id}/state")

    async def run_audit(self, run_id: str) -> list[dict[str, Any]]:
        return await self._list_all(f"runs/{run_id}/audit")

    # ------------------------------------------------------------------ bilgi bankası

    # Bu bölümdeki ve CRM bölümündeki okumalar ``normalize`` ile tek biçime çevrilir.

    async def event_info(self) -> dict[str, Any]:
        return normalize.event(await self._get("event"))

    async def tickets(self) -> list[dict[str, Any]]:
        return [normalize.tier(t) for t in _items(await self._get("tickets"))]

    async def ticket(self, tier_id: str) -> dict[str, Any]:
        return normalize.tier(await self._get(f"tickets/{tier_id}"))

    async def campaigns(self, at: str | None = None) -> list[dict[str, Any]]:
        return [normalize.campaign(c) for c in _items(await self._get("campaigns", at=at))]

    async def agenda(self) -> list[dict[str, Any]]:
        return [normalize.session(s) for s in _items(await self._get("agenda"))]

    async def meeting_slots(self) -> list[dict[str, Any]]:
        return [normalize.slot(s) for s in _items(await self._get("meeting-slots"))]

    async def faq(self) -> list[dict[str, Any]]:
        return [normalize.faq(f, i) for i, f in enumerate(_items(await self._get("faq")))]

    async def policies(self) -> dict[str, Any]:
        return await self._get("policies")

    # ------------------------------------------------------------------ CRM

    async def _state_leads(self) -> dict[str, dict[str, Any]] | None:
        """Run durumundaki lead özetleri (aşama ve izinler). Lead kaydı bu alanları taşımadığında kullanılır.

        Gerçek sandbox 28 Kasım 2026 akşamından itibaren lead kaydında izinleri ve aşamayı döndürmüyor;
        ikisi de yalnızca ``/runs/{run_id}/state`` yanıtında. Durum okunamazsa ``None`` döner."""
        try:
            if not self._run_id:
                await self.run_current()
            state = await self.run_state(self._run_id or "")
        except (SandboxError, SandboxUnavailable):
            return None
        if not isinstance(state, dict) or not isinstance(state.get("leads"), list):
            return None
        return {str(x.get("lead_id") or x.get("id")): x for x in state["leads"] if isinstance(x, dict)}

    @staticmethod
    def _with_state(raw: dict[str, Any], extra: dict[str, Any] | None) -> dict[str, Any]:
        """Eksik izin ve aşamayı run durumundan tamamlar. İzin bulunamadıysa bunu AÇIKÇA işaretler:
        ``permissions_unknown`` görülen lead'in eski (bayat) izinleri de kullanılmaz ve lead'e temas edilmez.
        Bayat izinle temas denemesi, opt-out etmiş müşteride sunucu engeline ve puan kaybına yol açar."""
        if not extra or not isinstance(extra.get("permissions"), dict):
            return {**raw, "permissions": {}, "permissions_unknown": True}
        return {**raw, **{k: extra[k] for k in ("deal_stage", "permissions") if raw.get(k) is None and k in extra}}

    async def leads(self, **filters: Any) -> list[dict[str, Any]]:
        raws = await self._list_all("leads", **filters)
        if any("permissions" not in x for x in raws):
            extra = await self._state_leads() or {}
            raws = [x if "permissions" in x else self._with_state(x, extra.get(str(x.get("lead_id") or x.get("id"))))
                    for x in raws]
        return [normalize.lead(x) for x in raws]

    async def lead(self, lead_id: str) -> Resp:
        resp = await self._request("GET", f"leads/{lead_id}")
        raw = resp.data
        if isinstance(raw, dict) and "permissions" not in raw:
            raw = self._with_state(raw, (await self._state_leads() or {}).get(lead_id))
        return Resp(normalize.lead(raw), resp.status, resp.headers)

    async def lead_timeline(self, lead_id: str) -> list[dict[str, Any]]:
        return await self._list_all(f"leads/{lead_id}/timeline")

    async def patch_lead(
        self, lead_id: str, fields: Mapping[str, Any], *, key: str, if_match: str | None = None
    ) -> Resp:
        resp = await self._request(
            "PATCH", f"leads/{lead_id}", json=dict(fields), key=key, if_match=if_match, klass="write"
        )
        data = normalize.lead(resp.data) if isinstance(resp.data, dict) and resp.data else resp.data
        return Resp(data, resp.status, resp.headers)

    async def create_activity(
        self, lead_id: str, kind: str, summary: str, *, key: str, due_at: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"lead_id": lead_id, "type": kind, "summary": summary[:4000]}
        if due_at:
            body["due_at"] = due_at
        return (await self._request("POST", "activities", json=body, key=key, klass="write")).data

    # ------------------------------------------------------------------ ticaret

    async def create_quote(
        self,
        lead_id: str,
        tier_id: str,
        *,
        key: str,
        quantity: int = 1,
        campaign_code: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"lead_id": lead_id, "tier_id": tier_id, "quantity": quantity}
        if campaign_code:
            body["campaign_code"] = campaign_code  # her zaman TEK kod
        return _need((await self._request("POST", "quotes", json=body, key=key, klass="write")).data, "quote_id")

    async def quote(self, quote_id: str) -> dict[str, Any]:
        return await self._get(f"quotes/{quote_id}")

    async def create_hold(self, quote_id: str, *, key: str) -> dict[str, Any]:
        return _need((
            await self._request("POST", "ticket-holds", json={"quote_id": quote_id}, key=key, klass="write")
        ).data, "hold_id")

    async def hold(self, hold_id: str) -> dict[str, Any]:
        return await self._get(f"ticket-holds/{hold_id}")

    async def release_hold(self, hold_id: str, *, key: str) -> dict[str, Any]:
        return (await self._request("DELETE", f"ticket-holds/{hold_id}", key=key, klass="write")).data

    async def confirm_order(
        self, quote_id: str, hold_id: str, *, key: str, approval_id: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"quote_id": quote_id, "hold_id": hold_id}
        if approval_id:
            body["approval_id"] = approval_id
        return _need((await self._request("POST", "orders/confirm", json=body, key=key, klass="confirm")).data, "order_id")

    async def orders(self, lead_id: str | None = None) -> list[dict[str, Any]]:
        return await self._list_all("orders", lead_id=lead_id)

    async def order(self, order_id: str) -> dict[str, Any]:
        return await self._get(f"orders/{order_id}")

    async def cancel_order(self, order_id: str, *, key: str) -> dict[str, Any]:
        return (await self._request("POST", f"orders/{order_id}/cancel", key=key, klass="write")).data

    async def create_eligibility_request(
        self, lead_id: str, tier_id: str, *, key: str, note: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"lead_id": lead_id, "tier_id": tier_id}
        if note:
            body["note"] = note[:500]
        return (await self._request("POST", "eligibility-requests", json=body, key=key, klass="write")).data

    async def eligibility_requests(self, lead_id: str | None = None, state: str | None = None) -> list[dict[str, Any]]:
        return _items(await self._get("eligibility-requests", lead_id=lead_id, state=state))

    async def create_matchmaking_request(
        self, lead_id: str, slot_id: str, *, key: str, note: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"lead_id": lead_id, "slot_id": slot_id}
        if note:
            body["note"] = note[:500]
        return (await self._request("POST", "matchmaking-requests", json=body, key=key, klass="write")).data

    async def matchmaking_requests(self, lead_id: str | None = None, state: str | None = None) -> list[dict[str, Any]]:
        return _items(await self._get("matchmaking-requests", lead_id=lead_id, state=state))

    # ------------------------------------------------------------------ ses

    async def start_simulation(
        self, lead_id: str, *, key: str, scenario_id: str | None = None, persona_id: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"lead_id": lead_id, "mode": "ai_to_ai_voice"}
        if scenario_id:
            body["scenario_id"] = scenario_id
        if persona_id:
            body["persona_id"] = persona_id
        return _need((await self._request("POST", "simulations/start", json=body, key=key, klass="voice")).data,
                     "simulation_id")

    async def simulation_turn(self, simulation_id: str, text: str, *, key: str) -> dict[str, Any]:
        return (
            await self._request(
                "POST", f"simulations/{simulation_id}/turns", json={"text": text[:4000]}, key=key, klass="voice"
            )
        ).data

    async def end_simulation(self, simulation_id: str, disposition: str, *, key: str) -> dict[str, Any]:
        return (
            await self._request(
                "POST", f"simulations/{simulation_id}/end", json={"disposition": disposition}, key=key, klass="write"
            )
        ).data

    async def simulation(self, simulation_id: str) -> dict[str, Any]:
        return await self._get(f"simulations/{simulation_id}")

    async def simulations(self, lead_id: str | None = None) -> list[dict[str, Any]]:
        return await self._list_all("simulations", lead_id=lead_id)

    # ------------------------------------------------------------------ yazılı kanallar

    async def send_message(
        self,
        lead_id: str,
        channel: str,
        text: str,
        *,
        key: str,
        subject: str | None = None,
        thread_id: str | None = None,
        in_reply_to: str | None = None,
    ) -> dict[str, Any]:
        if channel not in ("whatsapp", "email"):
            raise ValueError(f"Geçersiz kanal: {channel}")
        body: dict[str, Any] = {"lead_id": lead_id, "channel": channel, "text": text[:4000]}
        if subject:
            body["subject"] = subject[:200]
        if thread_id:
            body["thread_id"] = thread_id
        if in_reply_to:
            body["in_reply_to"] = in_reply_to
        return _need((await self._request("POST", "messages", json=body, key=key, klass="write")).data, "message_id")

    async def messages(
        self, lead_id: str | None = None, channel: str | None = None, thread_id: str | None = None
    ) -> list[dict[str, Any]]:
        return await self._list_all("messages", lead_id=lead_id, channel=channel, thread_id=thread_id)

    async def message(self, message_id: str) -> dict[str, Any]:
        return await self._get(f"messages/{message_id}")

    # ------------------------------------------------------------------ olaylar

    async def events(self, after: str | None = None, limit: int = 200) -> dict[str, Any]:
        page = await self._get("events", after=after, limit=limit)
        if isinstance(page, list):
            page = {"data": page}
        return {**page, "data": [normalize.feed_event(e) for e in page.get("data") or []]}


# ---------------------------------------------------------------------- yardımcılar


def _items(payload: Any) -> list[dict[str, Any]]:
    """Liste yanıtı ``{data: [...]}`` biçiminde de, çıplak liste olarak da gelebilir."""
    if isinstance(payload, list):
        return payload
    return list((payload or {}).get("data") or [])


def _need(data: Any, field_name: str) -> dict[str, Any]:
    """Yazma yanıtında beklenen kimlik yoksa (boş ya da bozuk 2xx gövdesi) sonuç belirsiz sayılır.

    Böyle bir yanıt "tamamlandı" diye kaydedilirse giden kutusu kalıcı olarak bozulur ve her yeniden denemede
    aynı hata çıkar. ``SandboxUnavailable`` fırlatmak işlemi bekleyen durumda bırakır: aynı anahtarla yeniden
    denenir ve sunucu gerçek yanıtı döndürür."""
    if not isinstance(data, dict) or not data.get(field_name):
        raise SandboxUnavailable(f"Yanıtta {field_name} yok; sonuç belirsiz.")
    return data


def _lower(headers: httpx.Headers) -> dict[str, str]:
    return {k.lower(): v for k, v in headers.items()}


def _json(response: httpx.Response) -> Any:
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError:
        return {}


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(0.0, min(30.0, float(raw)))
    except ValueError:
        return None


def _to_error(response: httpx.Response) -> SandboxError:
    body = _json(response)
    err = body.get("error", {}) if isinstance(body, dict) else {}
    if not isinstance(err, dict):  # {"error": "rate limited"} gibi zarfsız yanıt
        err = {"message": str(err)}
    if not err and isinstance(body, dict) and body.get("message"):
        err = {"message": str(body["message"])}
    code = err.get("code") or ("RATE_LIMITED" if response.status_code == 429 else f"HTTP_{response.status_code}")
    retryable = bool(err.get("retryable")) or code in RETRYABLE_CODES or response.status_code >= 500
    return SandboxError(
        status=response.status_code,
        code=code,
        message=err.get("message", ""),
        details=err.get("details"),
        request_id=err.get("request_id") or response.headers.get("x-request-id"),
        retryable=retryable,
    )
