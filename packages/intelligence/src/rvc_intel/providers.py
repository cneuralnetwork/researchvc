"""Provider-agnostic model interface with privacy gate, caching and usage accounting.

Supported providers: ``anthropic`` (official SDK, ``pip install rvc-intel[anthropic]``),
``openai``, ``openrouter``, ``openai_compatible`` (any OpenAI-style endpoint), ``gemini``,
``ollama`` (local), ``mock`` (deterministic, for tests) and ``none``.

Privacy rules (enforced in :class:`ModelGateway`):

* nothing is sent anywhere unless ``ai.enabled = true``
* non-local providers additionally require ``ai.allow_external = true``
* every outgoing message is passed through secret redaction
* all research content is wrapped as *untrusted data* by the callers (see prompts.py)
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx

from rvc_core.envcapture import redact
from rvc_core.errors import PolicyError, ValidationError

# USD per 1M tokens (input, output). Unknown models → cost not estimated.
PRICING = {
    "claude-opus-5": (5.0, 25.0), "claude-sonnet-5": (2.0, 10.0), "claude-haiku-4-5": (1.0, 5.0),
    "claude-opus-5-5": (4.0, 20.0), "claude-fable-5-1": (10.0, 50.0),
}
DEFAULT_MODELS = {
    "anthropic": {"synthesis": "claude-opus-5", "extraction": "claude-haiku-4-5"},
    "openai": {"synthesis": "", "extraction": ""},
    "ollama": {"synthesis": "llama3.1", "extraction": "llama3.1", "embedding": "nomic-embed-text"},
}
LOCAL_PROVIDERS = {"ollama", "mock", "none"}
REFUSAL_FALLBACK_MODELS = {"claude-opus-5", "claude-fable-5-1"}


@dataclass
class Completion:
    text: str
    data: Any | None
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False
    stop_reason: str | None = None


class ProviderError(Exception):
    pass


class Provider(Protocol):
    name: str
    local: bool

    def complete(self, system: str, messages: list[dict], *, model: str, schema: dict | None,
                 max_tokens: int) -> Completion: ...

    def embed(self, texts: list[str], *, model: str) -> list[list[float]]: ...


# ----------------------------------------------------------------------------- providers


class AnthropicProvider:
    name = "anthropic"
    local = False

    def __init__(self, api_key: str | None = None, base_url: str | None = None, fallbacks: bool = True):
        try:
            import anthropic
        except ImportError as e:
            raise ProviderError("the anthropic provider needs `pip install anthropic`") from e
        self._anthropic = anthropic
        kw: dict[str, Any] = {"max_retries": 2}
        if api_key:
            kw["api_key"] = api_key
        if base_url:
            kw["base_url"] = base_url
        self.client = anthropic.Anthropic(**kw)
        self.fallbacks = fallbacks

    def complete(self, system, messages, *, model, schema, max_tokens):
        a = self._anthropic
        kw: dict[str, Any] = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}
        if schema is not None:
            kw["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
        try:
            if self.fallbacks and model in REFUSAL_FALLBACK_MODELS:
                resp = self.client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                                        fallbacks="default", **kw)
            else:
                resp = self.client.messages.create(**kw)
        except a.RateLimitError as e:
            raise ProviderError(f"rate limited by Anthropic: {e}") from e
        except a.APIStatusError as e:
            raise ProviderError(f"Anthropic API error {e.status_code}: {e.message}") from e
        except a.APIConnectionError as e:
            raise ProviderError(f"cannot reach Anthropic: {e}") from e
        if resp.stop_reason == "refusal":
            raise ProviderError("model declined the request (stop_reason=refusal)")
        text = "".join(b.text for b in resp.content if b.type == "text")
        data = json.loads(text) if schema is not None and text else None
        return Completion(text, data, resp.model, resp.usage.input_tokens, resp.usage.output_tokens,
                          stop_reason=resp.stop_reason)

    def embed(self, texts, *, model):
        raise ProviderError("Anthropic has no embeddings endpoint; configure ai.embedding_provider")


class OpenAICompatibleProvider:
    """OpenAI, OpenRouter and any OpenAI-compatible endpoint (vLLM, LM Studio, ...)."""

    def __init__(self, name: str, base_url: str, api_key: str | None, local: bool = False, timeout: float = 120):
        self.name = name
        self.local = local
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(timeout=timeout)

    def _post(self, path: str, body: dict) -> dict:
        for attempt in range(3):
            try:
                r = self.http.post(self.base_url + path, json=body, headers=self.headers)
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise ProviderError(f"{self.name}: {e}") from e
                time.sleep(2**attempt)
                continue
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2**attempt)
                continue
            if r.status_code >= 400:
                raise ProviderError(f"{self.name} HTTP {r.status_code}: {r.text[:300]}")
            return r.json()
        raise ProviderError(f"{self.name}: retries exhausted")

    def complete(self, system, messages, *, model, schema, max_tokens):
        body: dict[str, Any] = {"model": model, "max_tokens": max_tokens,
                                "messages": [{"role": "system", "content": system}, *messages]}
        if schema is not None:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "output", "schema": schema, "strict": False}}
        d = self._post("/chat/completions", body)
        text = d["choices"][0]["message"].get("content") or ""
        u = d.get("usage") or {}
        return Completion(text, _parse_json(text) if schema is not None else None, d.get("model", model),
                          u.get("prompt_tokens", 0), u.get("completion_tokens", 0),
                          stop_reason=d["choices"][0].get("finish_reason"))

    def embed(self, texts, *, model):
        d = self._post("/embeddings", {"model": model, "input": texts})
        return [x["embedding"] for x in d["data"]]


class GeminiProvider:
    name = "gemini"
    local = False

    def __init__(self, api_key: str | None, base_url: str = "https://generativelanguage.googleapis.com/v1beta"):
        if not api_key:
            raise ProviderError("gemini needs GEMINI_API_KEY")
        self.key = api_key
        self.base = base_url.rstrip("/")
        self.http = httpx.Client(timeout=120)

    def complete(self, system, messages, *, model, schema, max_tokens):
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                    for m in messages]
        cfg: dict[str, Any] = {"maxOutputTokens": max_tokens}
        if schema is not None:
            cfg["responseMimeType"] = "application/json"
            cfg["responseJsonSchema"] = schema
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": cfg}
        r = self.http.post(f"{self.base}/models/{model}:generateContent", json=body,
                           headers={"x-goog-api-key": self.key})
        if r.status_code >= 400:
            raise ProviderError(f"gemini HTTP {r.status_code}: {r.text[:300]}")
        d = r.json()
        parts = d.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts)
        u = d.get("usageMetadata", {})
        return Completion(text, _parse_json(text) if schema is not None else None, model,
                          u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0))

    def embed(self, texts, *, model):
        out = []
        for t in texts:
            r = self.http.post(f"{self.base}/models/{model}:embedContent",
                               json={"content": {"parts": [{"text": t}]}}, headers={"x-goog-api-key": self.key})
            if r.status_code >= 400:
                raise ProviderError(f"gemini embed HTTP {r.status_code}")
            out.append(r.json()["embedding"]["values"])
        return out


class OllamaProvider:
    name = "ollama"
    local = True

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base = base_url.rstrip("/")
        self.http = httpx.Client(timeout=300)

    def complete(self, system, messages, *, model, schema, max_tokens):
        body: dict[str, Any] = {"model": model, "stream": False, "options": {"num_predict": max_tokens},
                                "messages": [{"role": "system", "content": system}, *messages]}
        if schema is not None:
            body["format"] = schema
        try:
            r = self.http.post(f"{self.base}/api/chat", json=body)
        except httpx.HTTPError as e:
            raise ProviderError(f"cannot reach Ollama at {self.base}: {e}") from e
        if r.status_code >= 400:
            raise ProviderError(f"ollama HTTP {r.status_code}: {r.text[:300]}")
        d = r.json()
        text = d.get("message", {}).get("content", "")
        return Completion(text, _parse_json(text) if schema is not None else None, model,
                          d.get("prompt_eval_count", 0), d.get("eval_count", 0))

    def embed(self, texts, *, model):
        r = self.http.post(f"{self.base}/api/embed", json={"model": model, "input": texts})
        if r.status_code >= 400:
            raise ProviderError(f"ollama embed HTTP {r.status_code}")
        return r.json()["embeddings"]


class MockProvider:
    """Deterministic provider for tests: returns queued responses or schema-shaped empties."""

    name = "mock"
    local = True

    def __init__(self, responses: list[Any] | None = None):
        self.responses = list(responses or [])
        self.calls: list[dict] = []

    def complete(self, system, messages, *, model, schema, max_tokens):
        self.calls.append({"system": system, "messages": messages, "schema": schema, "model": model})
        if self.responses:
            r = self.responses.pop(0)
            if isinstance(r, Exception):
                raise r
            text = r if isinstance(r, str) else json.dumps(r)
        else:
            text = json.dumps(_empty_for(schema)) if schema else "(mock response)"
        return Completion(text, _parse_json(text) if schema else None, model or "mock", len(str(messages)) // 4,
                          len(text) // 4)

    def embed(self, texts, *, model):
        return [hash_embedding(t) for t in texts]


def _empty_for(schema: dict | None) -> Any:
    if not schema:
        return {}
    if schema.get("type") == "object":
        return {k: _empty_for(v) for k, v in schema.get("properties", {}).items() if k in schema.get("required", [])}
    if schema.get("type") == "array":
        return []
    if schema.get("type") == "string":
        return ""
    if schema.get("type") in ("number", "integer"):
        return 0
    if schema.get("type") == "boolean":
        return False
    return None


def _parse_json(text: str) -> Any:
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except json.JSONDecodeError as e:
        raise ProviderError(f"model did not return valid JSON: {e}") from e


# ----------------------------------------------------------------------------- local embeddings

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def hash_embedding(text: str, dim: int = 256) -> list[float]:
    """Deterministic feature-hashing embedding (unigrams + bigrams). Offline, no model needed.

    It is a lexical similarity signal, not a semantic model; it keeps hybrid retrieval
    working when no embedding provider is configured.
    """
    toks = _TOKEN.findall(text.lower())
    feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
    v = [0.0] * dim
    for f in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
        v[h % dim] += 1.0 if (h >> 63) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return sum(x * y for x, y in zip(a, b, strict=False)) / (na * nb)


# ----------------------------------------------------------------------------- schema validation


def validate_schema(data: Any, schema: dict, path: str = "$") -> None:
    """Small JSON-Schema subset validator (type, properties, required, items, enum, bounds)."""
    t = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
    if t == "number":
        if not isinstance(data, (int, float)) or isinstance(data, bool):
            raise ValidationError(f"{path}: expected number")
    elif t == "integer":
        if not isinstance(data, int) or isinstance(data, bool):
            raise ValidationError(f"{path}: expected integer")
    elif isinstance(t, list):
        pass
    elif t in types and not isinstance(data, types[t]):
        raise ValidationError(f"{path}: expected {t}")
    if "enum" in schema and data not in schema["enum"]:
        raise ValidationError(f"{path}: {data!r} not in {schema['enum']}")
    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if "minimum" in schema and data < schema["minimum"]:
            raise ValidationError(f"{path}: below minimum")
        if "maximum" in schema and data > schema["maximum"]:
            raise ValidationError(f"{path}: above maximum")
    if t == "object":
        for r in schema.get("required", []):
            if r not in data:
                raise ValidationError(f"{path}: missing {r}")
        for k, v in data.items():
            if k in schema.get("properties", {}):
                validate_schema(v, schema["properties"][k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                raise ValidationError(f"{path}: unexpected key {k}")
    if t == "array":
        if "maxItems" in schema and len(data) > schema["maxItems"]:
            raise ValidationError(f"{path}: too many items")
        for i, x in enumerate(data):
            validate_schema(x, schema.get("items", {}), f"{path}[{i}]")


# ----------------------------------------------------------------------------- gateway


@dataclass
class AIConfig:
    enabled: bool = False
    allow_external: bool = False
    provider: str = "none"
    models: dict[str, str] = field(default_factory=dict)  # task → model
    base_url: str | None = None
    embedding_provider: str = "hash"  # hash | same
    embedding_model: str = ""
    max_input_chars: int = 60_000
    max_tokens: int = 4096
    monthly_token_limit: int | None = None
    anthropic_fallbacks: bool = True

    @classmethod
    def from_dict(cls, d: dict) -> AIConfig:
        c = cls()
        for k, v in (d or {}).items():
            if hasattr(c, k):
                setattr(c, k, v)
        return c

    def model_for(self, task: str) -> str:
        if task in self.models and self.models[task]:
            return self.models[task]
        defaults = DEFAULT_MODELS.get(self.provider, {})
        kind = "extraction" if task in ("extraction", "classification", "claims") else "synthesis"
        return self.models.get(kind) or defaults.get(kind, "")


def build_provider(cfg: AIConfig) -> Provider | None:
    p = cfg.provider
    env = os.environ
    if p in ("none", "", None):
        return None
    if p == "mock":
        return MockProvider()
    if p == "anthropic":
        return AnthropicProvider(base_url=cfg.base_url, fallbacks=cfg.anthropic_fallbacks)
    if p == "openai":
        return OpenAICompatibleProvider("openai", cfg.base_url or "https://api.openai.com/v1", env.get("OPENAI_API_KEY"))
    if p == "openrouter":
        return OpenAICompatibleProvider("openrouter", cfg.base_url or "https://openrouter.ai/api/v1",
                                        env.get("OPENROUTER_API_KEY"))
    if p == "openai_compatible":
        if not cfg.base_url:
            raise ProviderError("openai_compatible needs ai.base_url")
        local = bool(re.match(r"^https?://(localhost|127\.0\.0\.1|\[::1\])[:/]", cfg.base_url))
        return OpenAICompatibleProvider("openai_compatible", cfg.base_url, env.get("RVC_AI_API_KEY"), local=local)
    if p == "gemini":
        return GeminiProvider(env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY"))
    if p == "ollama":
        return OllamaProvider(cfg.base_url or env.get("OLLAMA_HOST", "http://localhost:11434"))
    raise ProviderError(f"unknown AI provider {p!r}")


class ModelGateway:
    """The only path by which research content reaches a model."""

    def __init__(self, cfg: AIConfig, cache_path: Path | None = None, provider: Provider | None = None):
        self.cfg = cfg
        self._provider = provider
        self._built = provider is not None
        self.cache = None
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache = sqlite3.connect(cache_path, timeout=30, isolation_level=None)
            self.cache.execute("CREATE TABLE IF NOT EXISTS completions (key TEXT PRIMARY KEY, model TEXT, text TEXT,"
                               " created_at REAL)")
            self.cache.execute("CREATE TABLE IF NOT EXISTS usage (ts REAL, task TEXT, provider TEXT, model TEXT,"
                               " input_tokens INT, output_tokens INT, cost_usd REAL, cached INT)")

    @property
    def provider(self) -> Provider | None:
        if not self._built:
            self._provider = build_provider(self.cfg)
            self._built = True
        return self._provider

    def available(self) -> bool:
        if not self.cfg.enabled or self.cfg.provider in ("none", ""):
            return False
        p = self.cfg.provider
        return p in LOCAL_PROVIDERS or self.cfg.allow_external or self._is_local_endpoint()

    def _is_local_endpoint(self) -> bool:
        return bool(self.cfg.base_url and re.match(r"^https?://(localhost|127\.0\.0\.1|\[::1\])[:/]", self.cfg.base_url))

    def check_policy(self) -> None:
        if not self.cfg.enabled:
            raise PolicyError("AI processing is disabled for this project",
                              hint="enable with `rvc config set ai.enabled true` (and choose ai.provider)")
        prov = self.provider
        if prov is None:
            raise PolicyError("no AI provider configured", hint="set ai.provider (anthropic, openai, ollama, ...)")
        if not prov.local and not self.cfg.allow_external and not self._is_local_endpoint():
            raise PolicyError(f"sending research content to external provider '{prov.name}' is not allowed",
                              hint="set ai.allow_external = true to permit it, or use a local provider (ollama)")

    def usage_this_month(self) -> int:
        if not self.cache:
            return 0
        start = time.time() - 30 * 86400
        r = self.cache.execute("SELECT COALESCE(SUM(input_tokens+output_tokens),0) FROM usage WHERE ts>? AND cached=0",
                               (start,)).fetchone()
        return int(r[0])

    def complete(self, task: str, system: str, user: str, *, schema: dict | None = None, prompt_version: str = "v1",
                 max_tokens: int | None = None) -> Completion:
        self.check_policy()
        assert self.provider is not None
        model = self.cfg.model_for(task)
        if not model:
            raise PolicyError(f"no model configured for task '{task}'", hint=f"set ai.models.{task}")
        user = redact(user)
        if len(user) > self.cfg.max_input_chars:
            raise ValidationError(f"input for {task} is {len(user)} chars, above ai.max_input_chars "
                                  f"({self.cfg.max_input_chars}); narrow the scope instead of truncating")
        key = hashlib.sha256(json.dumps([self.provider.name, model, task, prompt_version, system, user, schema],
                                        sort_keys=True).encode()).hexdigest()
        if self.cache:
            row = self.cache.execute("SELECT text, model FROM completions WHERE key=?", (key,)).fetchone()
            if row:
                data = json.loads(row[0]) if schema else None
                self._record(task, row[1], 0, 0, cached=True)
                return Completion(row[0], data, row[1], cached=True)
        limit = self.cfg.monthly_token_limit
        if limit and self.usage_this_month() >= limit:
            raise PolicyError("AI token limit for this project reached", hint="raise ai.monthly_token_limit")
        last: Exception | None = None
        for _ in range(2):
            try:
                c = self.provider.complete(system, [{"role": "user", "content": user}], model=model, schema=schema,
                                           max_tokens=max_tokens or self.cfg.max_tokens)
                if schema is not None:
                    validate_schema(c.data, schema)
                break
            except (ProviderError, ValidationError) as e:
                last = e
        else:
            raise ProviderError(f"{task} failed after retries: {last}")
        self._record(task, c.model, c.input_tokens, c.output_tokens, cached=False)
        if self.cache:
            self.cache.execute("INSERT OR REPLACE INTO completions VALUES (?,?,?,?)", (key, c.model, c.text, time.time()))
        return c

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        """Embeddings. Defaults to the offline hash embedder; providers only when allowed."""
        if self.cfg.embedding_provider == "same" and self.available():
            self.check_policy()
            assert self.provider is not None
            model = self.cfg.embedding_model or DEFAULT_MODELS.get(self.cfg.provider, {}).get("embedding", "")
            return self.provider.embed([redact(t) for t in texts], model=model), f"{self.provider.name}:{model}"
        return [hash_embedding(t) for t in texts], "hash-256"

    def _record(self, task: str, model: str, it: int, ot: int, cached: bool) -> None:
        if not self.cache:
            return
        price = PRICING.get(model)
        cost = (it * price[0] + ot * price[1]) / 1e6 if price else None
        self.cache.execute("INSERT INTO usage VALUES (?,?,?,?,?,?,?,?)",
                           (time.time(), task, self.provider.name if self.provider else "", model, it, ot, cost,
                            int(cached)))

    def usage_summary(self) -> dict:
        if not self.cache:
            return {}
        rows = self.cache.execute("SELECT task, model, COUNT(*), SUM(input_tokens), SUM(output_tokens), SUM(cost_usd),"
                                  " SUM(cached) FROM usage GROUP BY task, model").fetchall()
        return {"by_task": [{"task": r[0], "model": r[1], "calls": r[2], "input_tokens": r[3], "output_tokens": r[4],
                             "estimated_cost_usd": round(r[5], 4) if r[5] is not None else None, "cache_hits": r[6]}
                            for r in rows]}


def gateway_for_repo(repo, provider: Provider | None = None) -> ModelGateway:
    return ModelGateway(AIConfig.from_dict(repo.config.get("ai", {})), repo.dir / "cache" / "ai.db", provider)
