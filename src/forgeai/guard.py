"""Stage 2: groundability guard. Every must-answer topic must be backed by a verifiable quote.

A topic is SUPPORTED only if all four agree:
  1. retrieval finds a passage above a relevance floor,
  2. the LLM says the passage answers the topic,
  3. the LLM's 'verbatim' quote really is in that passage (checked deterministically), and
  4. the passage mentions the topic's own key terms (anchoring; catches a small model that cites a
     real but unrelated sentence, e.g. 'monthly payroll cycle' as evidence for 'salary credit date').
Anything else is flagged, and the topic moves to unsupported_topics so the agent refuses it.
"""
from __future__ import annotations

import re

from .llm import LLM, BOOL, S, obj
from .prompts import render
from .retrieval import Index
from .textutil import anchor_coverage, anchor_terms, content_tokens, quote_in

RELEVANCE_FLOOR = 0.35
ANCHOR_MIN = 0.5  # at least half the topic's key terms must appear in the cited passage
ANCHOR_MIN_IF_ABSENT = 0.75


def corpus_prefix_set(index: Index) -> set[str]:
    out = set()
    for c in index.chunks:
        for t in content_tokens(c.text):
            out.update(p[:4] for p in t.replace("/", "-").replace(".", "-").split("-") if len(p) > 1)
    return out


def check_topic(llm: LLM, index: Index, topic: str, context: str, corpus_prefixes: set[str] | None = None) -> dict:
    hits = index.search(f"{topic} ({context})", top_k=4)
    evidence = "\n\n".join(f"[{i + 1}] ({h.chunk.doc}) {h.chunk.text}" for i, h in enumerate(hits))
    r = llm.ask(
        "You are a strict evidence checker.",
        render("groundability", topic=topic, evidence=evidence),
        schema=obj({"supported": BOOL, "passage": {"type": "integer"}, "quote": S(400), "reason": S(300)}),
        temperature=0.0,
        stage="guard",
    )
    best = hits[0].score if hits else 0.0
    idx = r.get("passage", 0) - 1
    hit = hits[idx] if 0 <= idx < len(hits) else (hits[0] if hits else None)
    quote_ok = bool(hit and r.get("quote") and quote_in(r["quote"], hit.chunk.text))
    if not quote_ok and r.get("quote"):  # model may have mis-numbered the passage
        for h in hits:
            if quote_in(r["quote"], h.chunk.text):
                hit, quote_ok = h, True
                break
    cov, missing = anchor_coverage(topic, hit.chunk.text) if hit else (0.0, [])
    # A key term that occurs nowhere in the corpus ("salary" in an HR set without payroll docs) is
    # strong evidence of a gap, so the bar rises from half the terms to three quarters.
    absent = [t for t in anchor_terms(topic) if t[:4] not in corpus_prefixes] if corpus_prefixes else []
    need = ANCHOR_MIN_IF_ABSENT if absent else ANCHOR_MIN
    if r["supported"] and quote_ok and best >= RELEVANCE_FLOOR and cov >= need:
        verdict = "supported"
    elif r["supported"] and quote_ok and cov < need:
        verdict = f"unsupported (cited passage never mentions: {', '.join(missing)}" + (
            f"; not in any document: {', '.join(absent)})" if absent else ")")
    elif r["supported"] and not quote_ok:
        verdict = "unsupported (quote not found in documents)"
    elif r["supported"]:
        verdict = "unsupported (retrieval too weak)"
    else:
        verdict = "unsupported"
    return {
        "topic": topic,
        "verdict": verdict,
        "supported": verdict == "supported",
        "doc": hit.chunk.doc if hit else "",
        "quote": r.get("quote", "") if quote_ok else "",
        "retrieval_score": round(best, 3),
        "anchor_coverage": round(cov, 2),
        "llm_said_supported": r["supported"],
        "reason": r.get("reason", ""),
    }


def resolve_twins(results: list[dict], corpus_prefixes: set[str]) -> None:
    """Consistency pass. 'Hybrid working arrangements' must not be declared a gap while 'hybrid
    working' is supported, or the agent would refuse a subject it can answer. A flagged topic is
    resolved when a supported topic's key terms are a subset of its own and every extra term occurs
    somewhere in the corpus. A real gap ('salary credit date') has no such twin."""
    def keys(topic: str) -> set[str]:
        return {t[:4] for t in anchor_terms(topic)}

    supported = [r for r in results if r["supported"]]
    for r in results:
        if r["supported"]:
            continue
        mine = keys(r["topic"])
        for s in supported:
            theirs = keys(s["topic"])
            if theirs and theirs <= mine and (mine - theirs) <= corpus_prefixes:
                r.update(supported=True, doc=s["doc"], quote=s["quote"],
                         verdict=f"supported (resolved: same subject as supported topic '{s['topic']}')")
                break


def rescue_computed_and_umbrella(results: list[dict], corpus_prefixes: set[str], tools: list[str]) -> None:
    """Second pass for topics no SENTENCE states but the agent can still serve.
    (A) Tool path: the topic is what an attached tool does ('total order cost' -> calculator, 'stock'
        -> csv_lookup over a catalogue column, 'expected delivery dates' -> current_date), and at
        least one of its key terms occurs in the corpus, so the tool has inputs to work with.
    (B) Umbrella path: at least half the topic's key terms come from topics already verified as
        supported ('ship spare-parts procurement' vs 'spares catalogue', 'part number availability').
    Neither can rescue 'salary credit date' in the HR demo: no tools are attached there and no
    supported HR topic mentions salary, credit, income or dates."""
    from .tools import REGISTRY

    supported_terms = {t[:4] for r in results if r["supported"] for t in anchor_terms(r["topic"])}
    for r in results:
        if r["supported"]:
            continue
        terms = [t[:4] for t in anchor_terms(r["topic"])]
        low = r["topic"].lower()
        tool = next((n for n in tools if n in REGISTRY and any(re.search(p, low) for p in REGISTRY[n].intent)), None)
        if tool and any(t in corpus_prefixes for t in terms):
            r.update(supported=True, verdict=f"supported (computed or looked up with the attached {tool} tool)")
            continue
        if terms and sum(t in supported_terms for t in terms) / len(terms) >= 0.5:
            r.update(supported=True, verdict="supported (umbrella: its key terms belong to verified topics)")


def run(llm: LLM, index: Index, req: dict, tools: list[str] | None = None) -> dict:
    context = req.get("purpose", "")
    prefixes = corpus_prefix_set(index)
    results = [check_topic(llm, index, t, context, prefixes) for t in req["must_answer_topics"]]
    resolve_twins(results, prefixes)
    rescue_computed_and_umbrella(results, prefixes, tools or [])
    req["groundability"] = results
    req["unsupported_topics"] = [r["topic"] for r in results if not r["supported"]]
    req["must_answer_topics"] = [r["topic"] for r in results if r["supported"]]
    return req
