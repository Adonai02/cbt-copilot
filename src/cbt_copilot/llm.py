"""Provider-agnostic chat layer (OpenAI / Gemini / Ollama) over the OpenAI-compatible API.

* one code path: the `openai` SDK with a per-provider `base_url`
* SQLite disk cache keyed by sha256(provider, model, messages, temperature, max_tokens, sample_idx)
* tenacity retries on 429 / 5xx / timeouts
* per-provider thread pools + tqdm
* usage ledger (tokens, latency) tagged with the calling method
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterable

import openai
from openai import OpenAI
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential
from tqdm.auto import tqdm

from . import config


# ----------------------------------------------------------------------------- result type
@dataclass
class LLMResult:
    text: str
    in_tokens: int = 0
    out_tokens: int = 0
    latency_s: float = 0.0
    cached: bool = False
    provider: str = ""
    model: str = ""
    reasoning: str | None = None  # hidden "thinking" text, if the model returned any

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Usage:
    """Aggregated usage of all calls made for one item by one method."""

    calls: int = 0
    in_tokens: int = 0
    out_tokens: int = 0
    latency_s: float = 0.0
    cached_calls: int = 0

    def add(self, r: LLMResult) -> "Usage":
        self.calls += 1
        self.in_tokens += r.in_tokens
        self.out_tokens += r.out_tokens
        self.latency_s += r.latency_s
        self.cached_calls += int(r.cached)
        return self

    def to_dict(self) -> dict:
        return asdict(self)


# ----------------------------------------------------------------------------- disk cache
class Cache:
    def __init__(self, path=config.LLM_CACHE_PATH):
        self.path = str(path)
        self._lock = threading.Lock()
        self._local = threading.local()
        with self._conn() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, provider TEXT, model TEXT,"
                " request TEXT, response TEXT, created REAL)"
            )

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, timeout=60, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn = conn
        return conn

    def get(self, key: str) -> dict | None:
        row = self._conn().execute("SELECT response FROM cache WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, provider: str, model: str, request: dict, response: dict) -> None:
        with self._lock:
            c = self._conn()
            c.execute(
                "INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?)",
                (key, provider, model, json.dumps(request), json.dumps(response), time.time()),
            )
            c.commit()

    def count(self) -> int:
        return self._conn().execute("SELECT COUNT(*) FROM cache").fetchone()[0]


_CACHE: Cache | None = None


def get_cache() -> Cache:
    global _CACHE
    if _CACHE is None:
        _CACHE = Cache()
    return _CACHE


def cache_key(provider: str, model: str, messages: list[dict], temperature: float, max_tokens: int, sample_idx: int) -> str:
    payload = json.dumps([provider, model, messages, temperature, max_tokens, sample_idx], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- usage ledger
LEDGER: list[dict] = []
_LEDGER_LOCK = threading.Lock()


def ledger_df():
    import pandas as pd

    return pd.DataFrame(LEDGER)


# ----------------------------------------------------------------------------- API recording
_RECORDER: list[dict] | None = None


@contextmanager
def record_api_calls():
    """Record the exact HTTP exchange of every LLM call made inside the block (used for the API showcase).

    Inside the block calls skip the SQLite cache (they go live to the provider) and are not written to it, so the
    cached experiment results stay untouched. Yields the list that receives one dict per HTTP call:
    method, url, headers (API key redacted), request_body, status, response_body, latency_s.
    """
    global _RECORDER
    prev, _RECORDER = _RECORDER, []
    try:
        yield _RECORDER
    finally:
        _RECORDER = prev


def _record(http_response, latency: float) -> None:
    req = http_response.request
    headers = {k: ("Bearer ***" if k.lower() == "authorization" else v) for k, v in req.headers.items()
               if k.lower() in ("content-type", "authorization")}
    _RECORDER.append({"method": req.method, "url": str(req.url), "headers": headers,
                      "request_body": json.loads(req.content), "status": http_response.status_code,
                      "response_body": http_response.json(), "latency_s": round(latency, 3)})


# ----------------------------------------------------------------------------- clients
_CLIENTS: dict[str, OpenAI] = {}
_MODEL_FLAGS: dict[str, dict] = {}  # per-model quirks learnt at runtime (no temperature, max_completion_tokens)


def get_client(provider: str) -> OpenAI:
    if provider not in _CLIENTS:
        spec = config.PROVIDERS[provider]
        key = os.getenv(spec["api_key_env"]) if spec["api_key_env"] else "ollama"
        if not key:
            raise RuntimeError(f"{spec['api_key_env']} is not set - add it to .env to use provider '{provider}'.")
        _CLIENTS[provider] = OpenAI(base_url=spec["base_url"], api_key=key, timeout=900, max_retries=0)
    return _CLIENTS[provider]


def provider_available(provider: str) -> bool:
    spec = config.PROVIDERS[provider]
    if spec["api_key_env"] and not os.getenv(spec["api_key_env"]):
        return False
    return bool(config.model_for(provider)) or provider == "ollama"


def list_models(provider: str) -> list[str]:
    """Models currently served by a provider (pick one and put it in `.env`)."""
    return sorted(m.id for m in get_client(provider).models.list().data)


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError, openai.InternalServerError)):
        return True
    return isinstance(exc, openai.APIStatusError) and getattr(exc, "status_code", 0) >= 500


@retry(retry=retry_if_exception(_retryable), wait=wait_exponential(multiplier=2, min=2, max=120), stop=stop_after_attempt(8), reraise=True)
def _create(client: OpenAI, kwargs: dict):
    return client.chat.completions.create(**kwargs)


@retry(retry=retry_if_exception(_retryable), wait=wait_exponential(multiplier=2, min=2, max=120), stop=stop_after_attempt(8), reraise=True)
def _create_raw(client: OpenAI, kwargs: dict):
    """Same call, but keeps the raw HTTP request/response (for the API showcase)."""
    return client.chat.completions.with_raw_response.create(**kwargs)


def _request_kwargs(provider: str, model: str, messages, temperature, max_tokens, sample_idx) -> dict:
    flags = _MODEL_FLAGS.setdefault(f"{provider}:{model}", {})
    kw: dict[str, Any] = {"model": model, "messages": messages}
    if not flags.get("no_temperature"):
        kw["temperature"] = temperature
    if flags.get("max_completion_tokens"):
        kw["max_completion_tokens"] = max_tokens
    else:
        kw["max_tokens"] = max_tokens
    if provider in ("openai", "ollama") and not flags.get("no_seed"):
        kw["seed"] = config.SEED + sample_idx
    if provider == "ollama":
        # Thinking models (qwen3.x, gpt-oss, ...): disable hidden reasoning so every method is
        # compared on the *same* model behaviour - reasoning is induced only by our prompts.
        if os.getenv("OLLAMA_THINK", "false").lower() in ("0", "false", "no", "off"):
            kw["reasoning_effort"] = "none"
    return kw


def chat(
    messages: list[dict],
    *,
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = config.MAX_TOKENS,
    sample_idx: int = 0,
    method: str = "",
    item_id: Any = None,
    use_cache: bool = True,
) -> LLMResult:
    provider = provider or config.PRIMARY_PROVIDER
    model = model or config.model_for(provider)
    key = cache_key(provider, model, messages, temperature, max_tokens, sample_idx)
    cache = get_cache()
    recording = _RECORDER is not None
    hit = cache.get(key) if (use_cache and not recording) else None
    if hit is not None:
        res = LLMResult(**{**hit, "cached": True})
    elif os.getenv("LLM_CACHE_ONLY", "0") == "1":
        raise RuntimeError(f"LLM_CACHE_ONLY=1 and no cached response ({method}, item {item_id})")
    else:
        res = _call(provider, model, messages, temperature, max_tokens, sample_idx)
        if not recording:
            cache.put(key, provider, model,
                      {"messages": messages, "temperature": temperature, "max_tokens": max_tokens, "sample_idx": sample_idx},
                      {k: v for k, v in res.to_dict().items() if k != "cached"})
    with _LEDGER_LOCK:
        LEDGER.append({"method": method, "item_id": item_id, **res.to_dict()})
    return res


def _call(provider, model, messages, temperature, max_tokens, sample_idx) -> LLMResult:
    client = get_client(provider)
    flags = _MODEL_FLAGS.setdefault(f"{provider}:{model}", {})
    for _attempt in range(4):
        kw = _request_kwargs(provider, model, messages, temperature, max_tokens, sample_idx)
        t0 = time.perf_counter()
        try:
            if _RECORDER is not None:
                raw = _create_raw(client, kw)
                resp = raw.parse()
                _record(raw.http_response, time.perf_counter() - t0)
            else:
                resp = _create(client, kw)
        except openai.BadRequestError as e:  # reasoning-model quirks -> drop the param, remember it
            msg = str(e).lower()
            if "temperature" in msg and not flags.get("no_temperature"):
                flags["no_temperature"] = True
                continue
            if "max_tokens" in msg and not flags.get("max_completion_tokens"):
                flags["max_completion_tokens"] = True
                continue
            if "seed" in msg and not flags.get("no_seed"):
                flags["no_seed"] = True
                continue
            raise
        latency = time.perf_counter() - t0
        choice = resp.choices[0]
        msg = choice.message
        extra = getattr(msg, "model_extra", None) or {}
        reasoning = extra.get("reasoning") or extra.get("reasoning_content")
        usage = resp.usage
        return LLMResult(
            text=msg.content or "",
            in_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            out_tokens=getattr(usage, "completion_tokens", 0) or 0,
            latency_s=round(latency, 3),
            cached=False,
            provider=provider,
            model=model,
            reasoning=reasoning,
        )
    raise RuntimeError("chat(): could not satisfy model parameter constraints")


def smoke_test(provider: str, model: str | None = None) -> LLMResult:
    return chat(
        [{"role": "user", "content": 'Reply with exactly this JSON and nothing else: {"ok": true}'}],
        provider=provider, model=model, max_tokens=50, method="smoke_test", use_cache=False,
    )


# ----------------------------------------------------------------------------- concurrency
def run_parallel(fn: Callable[[Any], Any], items: Iterable[Any], *, provider: str, desc: str = "", workers: int | None = None) -> list:
    """Map `fn` over items with the provider's worker count; preserves order; shows tqdm."""
    items = list(items)
    n = workers or config.PROVIDERS.get(provider, {}).get("workers", 1)
    if n <= 1:
        return [fn(x) for x in tqdm(items, desc=desc, leave=False)]
    with ThreadPoolExecutor(max_workers=n) as ex:
        return list(tqdm(ex.map(fn, items), total=len(items), desc=desc, leave=False))
