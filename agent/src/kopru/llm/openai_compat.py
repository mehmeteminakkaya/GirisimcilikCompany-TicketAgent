"""OpenAI uyumlu sohbet API'leriyle (DeepSeek, GPT-4.1 ailesi vb.) müşteriyi anlama.

Claude anlayıcısının yedeği: aynı istem, aynı şema, aynı birleştirme (``claude.merge``). Fark yalnızca taşıma
katmanında. Bu sağlayıcılar şemayı her zaman zorlamadığı için gelen JSON alan alan denetlenir; eksik ya da geçersiz
alan güvenli varsayılana çekilir. Çağrı başarısız olursa kural tabanlı anlayıcının sonucu kullanılır.

    KOPRU_LLM_BACKEND=openai
    KOPRU_LLM_BASE_URL=https://api.deepseek.com      # ya da https://api.openai.com/v1
    KOPRU_LLM_MODEL=deepseek-chat                    # ya da gpt-4.1-mini vb.
    KOPRU_LLM_API_KEY=...                            # yalnızca agent/.env içinde
"""

from __future__ import annotations

import json
from typing import Any

from .claude import SCHEMA, SYSTEM, merge
from .understanding import RuleUnderstander, Understanding

_PROPS = SCHEMA["properties"]
_DEFAULTS: dict[str, Any] = {
    "language": "tr", "wants_language": "none", "purchase": "none", "opt_out": "none", "available_now": "unknown",
    "segment": "none", "tier": "none", "wants_channel": "none", "budget_usd": 0, "quantity": 0, "ack": "",
    "questions": [], "objections": [],
}

_FORMAT = ("\n\nYanıtın YALNIZCA tek bir JSON nesnesi olsun; başka metin yazma. Alanlar ve izin verilen değerler:\n"
           + json.dumps(_PROPS, ensure_ascii=False))


def clean(d: Any) -> dict[str, Any]:
    """Modelin JSON'unu şemaya uydurur: bilinmeyen değer atılır, eksik alan varsayılana çekilir."""
    d = d if isinstance(d, dict) else {}
    out: dict[str, Any] = {}
    for name, spec in _PROPS.items():
        value = d.get(name)
        kind = spec.get("type")
        if kind == "boolean":
            out[name] = value is True
        elif kind == "array":
            allowed = spec["items"]["enum"]
            out[name] = [v for v in value if v in allowed] if isinstance(value, list) else []
        elif kind in ("number", "integer"):
            try:
                out[name] = int(value) if kind == "integer" else float(value)
            except (TypeError, ValueError):
                out[name] = _DEFAULTS[name]
        elif "enum" in spec:
            out[name] = value if value in spec["enum"] else _DEFAULTS[name]
        else:
            out[name] = value if isinstance(value, str) else ""
    return out


class OpenAICompatUnderstander:
    """``ClaudeUnderstander`` ile aynı arayüz; OpenAI uyumlu ``/chat/completions`` uç noktasını kullanır."""

    blocking = True

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 30.0, client: Any | None = None) -> None:
        if client is None:
            import httpx

            client = httpx.Client(timeout=timeout)
        self.client, self.api_key, self.model = client, api_key, model
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.rules = RuleUnderstander()
        self.calls = self.failures = self.input_tokens = self.output_tokens = 0
        self.last_error: str | None = None

    def _ask(self, text: str, channel: str, pending_type: str | None) -> dict[str, Any]:
        self.calls += 1
        response = self.client.post(self.url, headers={"Authorization": f"Bearer {self.api_key}"}, json={
            "model": self.model,
            "temperature": 0,
            "max_tokens": 800,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM + _FORMAT},
                {"role": "user", "content": (f"kanal: {channel}\nbekleyen_soru: {pending_type or 'yok'}\n"
                                             f"<musteri_mesaji>\n{text[:2000]}\n</musteri_mesaji>")},
            ],
        })
        response.raise_for_status()
        body = response.json()
        usage = body.get("usage") or {}
        self.input_tokens += int(usage.get("prompt_tokens") or 0)
        self.output_tokens += int(usage.get("completion_tokens") or 0)
        choice = body["choices"][0]
        if choice.get("finish_reason") not in (None, "stop"):
            raise RuntimeError(f"finish_reason={choice.get('finish_reason')}")
        content = choice["message"]["content"] or ""
        start, end = content.find("{"), content.rfind("}")
        return clean(json.loads(content[start:end + 1]))

    def understand(self, text: str, *, channel: str, pending: dict[str, Any] | None, default_lang: str) -> Understanding:
        base = self.rules.understand(text, channel=channel, pending=pending, default_lang=default_lang)
        if not text.strip():
            return base
        pending_type = (pending if isinstance(pending, dict) else {"type": pending} if pending else {}).get("type")
        try:
            d = self._ask(text, channel, pending_type)
        except Exception as err:  # ağ, süre aşımı, bozuk JSON: kuralların sonucu kullanılır
            self.failures += 1
            self.last_error = f"{type(err).__name__}: {err}"[:200]
            return base
        return merge(base, d, pending_type, text)
