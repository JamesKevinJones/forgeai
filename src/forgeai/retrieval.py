"""Chunking + hybrid retrieval (BM25 + nomic embeddings), configured entirely by the agent definition."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .docs import Document
from .llm import embed

CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache"
TOKEN = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")
STOP = set(
    "a an the of to in on for and or is are was be by with as at it this that from what which who how "
    "do does i my me we our you your can if any not no will would should there their they them".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


@dataclass
class Chunk:
    id: str
    doc: str
    text: str


def chunk_documents(docs: list[Document], size: int, overlap: int) -> list[Chunk]:
    """Prose: paragraph-aware word windows. CSV: groups of whole rows with the header names inline."""
    chunks: list[Chunk] = []
    overlap = min(overlap, size // 2)
    for d in docs:
        if d.kind == "csv":
            lines = d.text.splitlines()
            avg = max(1, sum(len(l.split()) for l in lines) // max(1, len(lines)))
            per = max(1, size // avg)
            for i in range(0, len(lines), per):
                chunks.append(Chunk(f"{d.name}#{len(chunks)}", d.name, "\n".join(lines[i : i + per])))
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=#)", d.text) if p.strip()]
        words: list[str] = []
        for p in paras:
            words.extend(p.split())
            words.append("\n")
        start = 0
        n = len(words)
        while start < n:
            end = min(n, start + size)
            text = " ".join(words[start:end]).replace(" \n ", "\n").replace("\n ", "\n").strip()
            if text:
                chunks.append(Chunk(f"{d.name}#{len(chunks)}", d.name, text))
            if end == n:
                break
            start = end - overlap
    return chunks


class _EmbedCache:
    def __init__(self, model_tag: str = "nomic"):
        CACHE_DIR.mkdir(exist_ok=True)
        self.path = CACHE_DIR / f"embeddings-{model_tag}.json"
        self.data: dict[str, list[float]] = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                self.data = {}

    def get(self, texts: list[str]) -> np.ndarray:
        keys = [hashlib.sha1(t.encode()).hexdigest() for t in texts]
        missing = [(k, t) for k, t in zip(keys, texts) if k not in self.data]
        if missing:
            vecs = embed([t for _, t in missing])
            for (k, _), v in zip(missing, vecs):
                self.data[k] = v
            self.path.write_text(json.dumps(self.data))
        m = np.array([self.data[k] for k in keys], dtype=np.float32)
        return m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-9)


_CACHE: _EmbedCache | None = None


def _cache() -> _EmbedCache:
    global _CACHE
    if _CACHE is None:
        _CACHE = _EmbedCache()
    return _CACHE


@dataclass
class Hit:
    chunk: Chunk
    score: float  # hybrid score in [0, 1]
    dense: float  # raw cosine
    sparse: float  # normalised BM25


class Index:
    def __init__(self, chunks: list[Chunk], alpha: float = 0.6):
        self.chunks = chunks
        self.alpha = alpha  # weight of dense vs sparse
        self.toks = [tokens(c.text) for c in chunks]
        self.df = Counter(t for ts in self.toks for t in set(ts))
        self.avgdl = sum(map(len, self.toks)) / max(1, len(self.toks))
        # nomic-embed-text expects task prefixes
        self.vecs = _cache().get([f"search_document: {c.text}" for c in chunks]) if chunks else None

    def _bm25(self, q: list[str], k1: float = 1.4, b: float = 0.75) -> np.ndarray:
        n = len(self.chunks)
        scores = np.zeros(n, dtype=np.float32)
        for i, ts in enumerate(self.toks):
            tf = Counter(ts)
            dl = len(ts)
            s = 0.0
            for t in set(q):
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * dl / self.avgdl))
            scores[i] = s
        return scores

    def search(self, query: str, top_k: int = 5) -> list[Hit]:
        if not self.chunks:
            return []
        qv = _cache().get([f"search_query: {query}"])[0]
        dense = self.vecs @ qv
        sparse = self._bm25(tokens(query))
        # Sparse is squashed with a saturating curve instead of per-query min-max, so an
        # off-topic query keeps a LOW absolute score (min-max would always give the best chunk 1.0,
        # which would make min_score useless as an out-of-scope signal).
        sparse_n = 1 - np.exp(-sparse / 6.0)
        dense_n = np.clip((dense - 0.35) / 0.45, 0, 1)  # nomic cosine ~0.35 = unrelated, ~0.8 = same
        hybrid = self.alpha * dense_n + (1 - self.alpha) * sparse_n
        order = np.argsort(-hybrid)[:top_k]
        return [Hit(self.chunks[i], float(hybrid[i]), float(dense[i]), float(sparse_n[i])) for i in order]
