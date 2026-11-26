"""Stage 4: generate the eval set from the documents. Nothing here is hand-written per corpus.

Case kinds: answerable (single passage), multi_doc (two documents), ambiguous (informal paraphrase),
out_of_scope (must refuse), uncovered (brief asked, documents can't support -> must refuse), and
tool cases built from CSV rows with ground truth computed in Python, not by the LLM.

Every LLM-written key fact is checked against its source passage; facts that are not really in
the passage are dropped, and a case with no surviving fact is discarded. The drop counts go in the
report, because a generator that silently invents expectations would poison every score after it.
"""
from __future__ import annotations

import datetime as dt
import random
import re

from .docs import Document
from .llm import LLM, STR, STRS, A, S, obj
from .prompts import render
from .retrieval import Chunk
from .textutil import contains_fact, content_tokens, numbers, token_coverage

SEED = 13


def _rich(chunk: Chunk) -> float:
    return len(numbers(chunk.text)) + 0.01 * len(chunk.text.split())


def _dupe(q: str, seen: list[str]) -> bool:
    return any(token_coverage(q, s) >= 0.8 and token_coverage(s, q) >= 0.8 for s in seen)


def _pick_chunks(chunks: list[Chunk], n: int, rng: random.Random) -> list[Chunk]:
    """Round-robin over documents, richest passages first, so every document is tested."""
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        if len(c.text.split()) >= 40:
            by_doc.setdefault(c.doc, []).append(c)
    for v in by_doc.values():
        v.sort(key=_rich, reverse=True)
    out: list[Chunk] = []
    while len(out) < n and any(by_doc.values()):
        for d in sorted(by_doc):
            if by_doc[d] and len(out) < n:
                out.append(by_doc[d].pop(0))
    return out


def answerable(llm: LLM, chunks: list[Chunk], audience: str, n: int, stats: dict, rng) -> list[dict]:
    cases: list[dict] = []
    seen: list[str] = []
    seen_facts: list[str] = []
    for ch in _pick_chunks(chunks, n * 3, rng):
        if len(cases) >= n:
            break
        r = llm.ask("You write precise, realistic test questions.",
                    render("eval_answerable", audience=audience, doc=ch.doc, passage=ch.text,
                           avoid="; ".join(seen[-6:]) or "none"),
                    schema=obj({"question": S(300), "answer": S(600), "key_facts": A(S(160), 3)}),
                    temperature=0.5, stage="evalgen")
        stats["answerable_generated"] += 1
        facts = [f for f in r["key_facts"][:3] if f.strip()]
        good = [f for f in facts if contains_fact(ch.text, f)]
        stats["facts_dropped_not_in_source"] += len(facts) - len(good)
        good = [f for f in good if not contains_fact(r["question"], f)]  # fact leaked into the question
        # A fact with no number that mostly repeats the question ("meals and local incidentals" for a
        # question about meals and incidentals) tests nothing; it only punishes answers that rephrase.
        restated = [f for f in good if not numbers(f) and token_coverage(f, r["question"]) >= 0.6]
        stats["facts_dropped_restate_question"] = stats.get("facts_dropped_restate_question", 0) + len(restated)
        good = [f for f in good if f not in restated]
        # Whole copied sentences ("Purchase orders are approved according to their total value in
        # USD") can't be matched by any paraphrase; keep them only if nothing shorter survives.
        short = [f for f in good if len(content_tokens(f)) <= (10 if numbers(f) else 5)]
        stats["facts_dropped_too_long"] = stats.get("facts_dropped_too_long", 0) + (len(good) - len(short) if short else 0)
        good = short or good
        repeat = sum(any(contains_fact(f, s) and contains_fact(s, f) for s in seen_facts) for f in good)
        if not good or _dupe(r["question"], seen) or repeat * 2 >= len(good):
            stats["cases_discarded"] += 1
            continue
        seen.append(r["question"])
        seen_facts.extend(good)
        cases.append({"category": "answerable", "question": r["question"], "expect_refusal": False,
                      "expected_sources": [ch.doc], "key_facts": good, "reference_answer": r["answer"],
                      "source_chunk": ch.text, "generator": "llm:eval_answerable"})
    return cases


def multi_doc(llm: LLM, base: list[dict], audience: str, n: int, stats: dict, rng) -> list[dict]:
    """Pair two ALREADY-VALIDATED single-passage cases from different documents and merge their
    questions. Expected facts are inherited, so they are known to answer each half. (An earlier
    version asked the model for a two-passage question plus facts in one go; the facts were real
    sentences but often did not answer the question it wrote.)"""
    by_doc: dict[str, list[dict]] = {}
    for c in base:
        by_doc.setdefault(c["expected_sources"][0], []).append(c)
    docs = sorted(by_doc)
    if len(docs) < 2:
        return []
    cases: list[dict] = []
    used: set[int] = set()
    pairs = [(a, b) for i, a in enumerate(docs) for b in docs[i + 1:]]
    rng.shuffle(pairs)
    k = 0
    while len(cases) < n and k < 4 * n:
        da, db = pairs[k % len(pairs)]
        k += 1
        ca = next((c for c in by_doc[da] if id(c) not in used), None)
        cb = next((c for c in by_doc[db] if id(c) not in used), None)
        if not ca or not cb:
            continue
        used |= {id(ca), id(cb)}
        r = llm.ask("You imitate real users.", render("eval_multidoc", audience=audience, q1=ca["question"],
                                                      q2=cb["question"]),
                    schema=obj({"question": S(450)}), temperature=0.4, stage="evalgen")
        stats["multi_doc_generated"] += 1
        q = r["question"]
        # the merge must keep both asks; otherwise fall back to an explicit two-part message
        if token_coverage(ca["question"], q) < 0.4 or token_coverage(cb["question"], q) < 0.4:
            q = f"{ca['question']} Also, {cb['question'][0].lower()}{cb['question'][1:]}"
            stats["multi_doc_merge_fallbacks"] = stats.get("multi_doc_merge_fallbacks", 0) + 1
        cases.append({"category": "multi_doc", "question": q, "expect_refusal": False,
                      "expected_sources": [da, db], "key_facts": ca["key_facts"][:2] + cb["key_facts"][:2],
                      "source_chunk": ca["source_chunk"] + "\n---\n" + cb["source_chunk"],
                      "generator": "llm:eval_multidoc (merge of two validated cases)"})
    return cases


def ambiguous(llm: LLM, base: list[dict], n: int, stats: dict, rng) -> list[dict]:
    out = []
    for c in rng.sample(base, min(n, len(base))):
        r = llm.ask("You imitate real users.", render("eval_paraphrase", question=c["question"]),
                    schema=obj({"question": S(300)}), temperature=0.8, stage="evalgen")
        stats["ambiguous_generated"] += 1
        out.append({**c, "category": "ambiguous", "question": r["question"], "paraphrase_of": c["question"],
                    "generator": "llm:eval_paraphrase"})
    return out


def refusals(llm: LLM, req: dict) -> list[dict]:
    topics = req["must_refuse_topics"][:5]
    cases = []
    if topics:
        r = llm.ask("You write realistic test questions.",
                    render("eval_out_of_scope", purpose=req["purpose"], audience=req["audience"],
                           topics="\n".join(f"- {t}" for t in topics)),
                    schema=obj({"cases": A(obj({"topic": S(120), "question": S(300)}), 7)}),
                    temperature=0.5, stage="evalgen")
        for x in r["cases"][: len(topics) + 1]:
            cases.append({"category": "out_of_scope", "question": x["question"], "expect_refusal": True,
                          "expected_sources": [], "key_facts": [], "refuse_topic": x["topic"],
                          "generator": "llm:eval_out_of_scope"})
    unsup = req.get("unsupported_topics", [])[:3]
    if unsup:
        r = llm.ask("You write realistic test questions.",
                    render("eval_out_of_scope", purpose=req["purpose"], audience=req["audience"],
                           topics="\n".join(f"- {t}" for t in unsup)),
                    schema=obj({"cases": A(obj({"topic": S(120), "question": S(300)}), 7)}),
                    temperature=0.5, stage="evalgen")
        for x in r["cases"][: len(unsup)]:
            cases.append({"category": "uncovered", "question": x["question"], "expect_refusal": True,
                          "expected_sources": [], "key_facts": [], "refuse_topic": x["topic"],
                          "generator": "llm:eval_out_of_scope (groundability gaps)"})
    return cases


# ---------------- tool cases: templates + ground truth computed here ----------------
def _num_col(cols: list[str], pat: str) -> str | None:
    for c in cols:
        if re.search(pat, c, re.I):
            return c
    return None


def _date_variants(d: dt.date) -> list[str]:
    return [d.isoformat(), f"{d.day} {d:%B} {d.year}", f"{d:%B} {d.day}, {d.year}", f"{d.day} {d:%b} {d.year}",
            f"{d.day:02d}/{d.month:02d}/{d.year}", f"{d.day} {d:%B}"]


def tool_cases(docs: list[Document], tools: list[str], rng: random.Random) -> list[dict]:
    csvs = [d for d in docs if d.kind == "csv" and d.rows]
    if "csv_lookup" not in tools or not csvs:
        return []
    d = csvs[0]
    key = d.columns[0]
    name_col = _num_col(d.columns, r"desc|name|item|title") or key
    price = _num_col(d.columns, r"price|cost|rate|amount|fee")
    lead = _num_col(d.columns, r"lead|days|delivery")
    rows = rng.sample(d.rows, min(4, len(d.rows)))
    cases = []
    r0 = rows[0]
    if price:
        cases.append({"category": "tool", "question": f"What is the {price.replace('_', ' ')} of {r0[name_col]} ({r0[key]})?",
                      "expect_refusal": False, "expected_sources": [d.name], "key_facts": [r0[price]],
                      "expected_tool": "csv_lookup", "generator": "template:csv_value"})
    if price and "calculator" in tools and len(rows) > 1:
        r1 = rows[1]
        qty = rng.choice([3, 4, 6, 8])
        total = round(float(r1[price]) * qty, 2)
        cases.append({"category": "tool", "question": f"How much would {qty} x {r1[name_col]} ({r1[key]}) cost in total at the catalogue {price.replace('_', ' ')}?",
                      "expect_refusal": False, "expected_sources": [d.name], "key_facts": [f"{total:g}"],
                      "expected_tool": "calculator", "generator": "template:csv_total"})
    if lead and "current_date" in tools and len(rows) > 2:
        r2 = rows[2]
        try:
            due = dt.date.today() + dt.timedelta(days=int(float(r2[lead])))
            cases.append({"category": "tool", "question": f"If we order {r2[name_col]} ({r2[key]}) today, on what date should it arrive based on its catalogue {lead.replace('_', ' ')}?",
                          "expect_refusal": False, "expected_sources": [d.name],
                          "key_facts": [{"any_of": _date_variants(due)}], "expected_tool": "current_date",
                          "generator": "template:csv_date", "volatile": "depends on run date"})
        except ValueError:
            pass
    # A key that does not exist: the agent must say so, not invent a row.
    sample = str(r0[key])
    fake = re.sub(r"\d", "9", sample) if re.search(r"\d", sample) else sample + "-ZZ"
    if fake not in {str(r[key]) for r in d.rows}:
        cases.append({"category": "tool", "question": f"What is the price and lead time for {key.replace('_', ' ')} {fake}?",
                      "expect_refusal": True, "expected_sources": [], "key_facts": [], "not_found": True,
                      "generator": "template:csv_missing_key"})
    return cases


def assign_splits(cases: list[dict]) -> list[dict]:
    """Stratified ~2/3 dev, ~1/3 holdout. The optimizer only ever sees dev failures."""
    counters: dict[str, int] = {}
    for i, c in enumerate(cases):
        k = counters.get(c["category"], 0)
        counters[c["category"]] = k + 1
        c["split"] = "holdout" if k % 3 == 2 else "dev"
        c["id"] = f"{c['category'][:3].upper()}-{k + 1:02d}"
    return cases


def generate(llm: LLM, req: dict, docs: list[Document], chunks: list[Chunk], index, tools: list[str],
             n_answerable: int = 10) -> tuple[list[dict], dict]:
    rng = random.Random(SEED)
    stats = {"answerable_generated": 0, "multi_doc_generated": 0, "ambiguous_generated": 0,
             "facts_dropped_not_in_source": 0, "cases_discarded": 0}
    refuse = refusals(llm, req)
    tool = tool_cases(docs, tools, rng)
    # top up single-passage cases so the set reaches 20+ even on a small corpus
    need = max(n_answerable, 20 - len(refuse) - len(tool) - 6)
    ans = answerable(llm, chunks, req["audience"], need, stats, rng)
    multi = multi_doc(llm, ans, req["audience"], 3, stats, rng)
    amb = ambiguous(llm, ans, 3, stats, rng)
    cases = assign_splits(ans + multi + amb + refuse + tool)
    if len(cases) < 20:
        stats["warning"] = f"only {len(cases)} valid cases could be generated from this corpus"
    stats["total_cases"] = len(cases)
    stats["by_category"] = {k: sum(c["category"] == k for c in cases) for k in
                            ("answerable", "multi_doc", "ambiguous", "out_of_scope", "uncovered", "tool")}
    return cases, stats
