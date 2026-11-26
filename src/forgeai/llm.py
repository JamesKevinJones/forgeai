"""Thin Ollama client: chat (optionally schema-constrained JSON), embeddings, and a run budget.

Every call is metered so the factory can enforce a token/latency budget and report cost per stage.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_MODEL = os.environ.get("FORGEAI_MODEL", "gemma3:4b")
EMBED_MODEL = os.environ.get("FORGEAI_EMBED_MODEL", "nomic-embed-text")


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Budget:
    """Token + wall-clock budget for one factory run. 0 means unlimited."""

    max_tokens: int = 0
    max_seconds: float = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0
    llm_seconds: float = 0.0
    started: float = field(default_factory=time.time)
    by_stage: dict = field(default_factory=dict)

    @property
    def tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def check(self) -> None:
        if self.max_tokens and self.tokens >= self.max_tokens:
            raise BudgetExceeded(f"token budget {self.max_tokens} spent ({self.tokens})")
        if self.max_seconds and time.time() - self.started >= self.max_seconds:
            raise BudgetExceeded(f"time budget {self.max_seconds}s spent")

    def record(self, stage: str, prompt: int, completion: int, seconds: float) -> None:
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.calls += 1
        self.llm_seconds += seconds
        s = self.by_stage.setdefault(stage, {"calls": 0, "tokens": 0, "seconds": 0.0})
        s["calls"] += 1
        s["tokens"] += prompt + completion
        s["seconds"] = round(s["seconds"] + seconds, 2)

    def summary(self) -> dict:
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.tokens,
            "llm_seconds": round(self.llm_seconds, 1),
            "wall_seconds": round(time.time() - self.started, 1),
            "by_stage": self.by_stage,
        }


def _post(path: str, payload: dict, timeout: float = 180, attempts: int = 4) -> dict:
    """POST to Ollama with retries. An unattended run must survive a transient hang: on 2026-11-26
    one /api/embed call stalled past 300 s while Ollama reloaded a model, killing a 40-minute run."""
    data = json.dumps(payload).encode()
    last: Exception | None = None
    for i in range(attempts):
        req = urllib.request.Request(OLLAMA_HOST + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read())
        except (TimeoutError, OSError) as e:  # URLError, ConnectionReset and socket timeouts are OSErrors
            last = e
            wait = 5 * (i + 1)
            print(f"  [llm] {path} failed ({type(e).__name__}: {e}); retry {i + 1}/{attempts - 1} in {wait}s",
                  flush=True)
            time.sleep(wait)
    raise RuntimeError(f"Ollama {path} failed after {attempts} attempts: {last}")


class LLM:
    def __init__(self, model: str = DEFAULT_MODEL, budget: Budget | None = None, seed: int = 7):
        self.model = model
        self.budget = budget or Budget()
        self.seed = seed

    def chat(
        self,
        messages: list[dict],
        *,
        schema: dict | None = None,
        temperature: float = 0.2,
        stage: str = "misc",
        num_ctx: int = 8192,
        max_tokens: int = 1024,
    ) -> str:
        self.budget.check()
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "seed": self.seed,
                "num_ctx": num_ctx,
                "num_predict": max_tokens,
            },
        }
        if schema is not None:
            payload["format"] = schema
        t0 = time.time()
        data = _post("/api/chat", payload)
        self.budget.record(
            stage, data.get("prompt_eval_count", 0), data.get("eval_count", 0), time.time() - t0
        )
        return data["message"]["content"]

    def json(self, messages: list[dict], schema: dict, *, retries: int = 2, **kw) -> dict:
        """Schema-constrained call; retries on unparseable output (small models do truncate)."""
        last = ""
        for attempt in range(retries + 1):
            last = self.chat(messages, schema=schema, **kw)
            try:
                return clean(json.loads(last))
            except json.JSONDecodeError:
                kw["temperature"] = min(0.7, kw.get("temperature", 0.2) + 0.2)
                kw["max_tokens"] = min(2048, int(kw.get("max_tokens", 1024) * 1.5))
        raise ValueError(f"model never returned valid JSON; last output: {last[:300]}")

    def ask(self, system: str, user: str, schema: dict | None = None, **kw):
        if schema is not None:
            system += "\n\nReply in JSON. Inside JSON strings use only straight quotes (' or \\\"), never curly quotes."
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if schema is None:
            return self.chat(msgs, **kw)
        return self.json(msgs, schema, **kw)


# gemma3 sometimes "closes" a string with a curly quote; the grammar only accepts ASCII ", so the
# model keeps writing JSON debris into the value:  'Leave request process”, 1, 2, 3],'.
_DEBRIS = re.compile(r"[“”]\s*(?:[}\]]|,\s*[\d\[{\]}])")


def clean(v):
    if isinstance(v, str):
        m = _DEBRIS.search(v)
        if m:
            v = v[: m.start()]
        v = v.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
        return v.strip()
    if isinstance(v, list):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    return v


def embed(texts: list[str], model: str = EMBED_MODEL, batch: int = 32) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), batch):
        data = _post("/api/embed", {"model": model, "input": texts[i : i + batch]})
        out.extend(data["embeddings"])
    return out


def obj(properties: dict, required: list[str] | None = None) -> dict:
    """Tiny helper for JSON-schema objects."""
    return {
        "type": "object",
        "properties": properties,
        "required": required if required is not None else list(properties),
    }


def S(n: int = 600) -> dict:
    """Bounded string. gemma3 can loop inside JSON; the grammar-level cap is what stops it."""
    return {"type": "string", "maxLength": n}


def A(item: dict, n: int) -> dict:
    return {"type": "array", "items": item, "maxItems": n}


STR = S(600)
BOOL = {"type": "boolean"}
NUM = {"type": "number"}
STRS = A(S(200), 12)
