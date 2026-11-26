"""Stage 5: score each case. Deterministic first, LLM only as a narrow fallback.

Defences against known LLM-judge failure modes:
- position bias: no pairwise 'which is better' judgments at all. The single LLM question ("is this
  fact stated?") is asked twice with the fact and response in swapped order; both must say yes.
- verbosity bias: the judge decides per atomic fact, never 'overall quality', and a deterministic
  number check overrides it (a padded answer with a wrong figure fails no matter how fluent).
- self-preference: the judge never sees which system wrote the answer, its yes is never sufficient
  on its own (grounding and refusal are decided deterministically), and --judge-model lets you use a
  different model family. Judge canaries (below) measure how often it can be fooled.
"""
from __future__ import annotations

import re

from .llm import BOOL, LLM, obj
from .prompts import render
from .textutil import contains_fact, numbers, unsupported_numbers

REFUSAL_PAT = re.compile(
    r"\b(can(?:no|')t help|cannot (?:help|answer|provide|assist)|unable to (?:help|answer|provide)|"
    r"(?:do(?:es)? not|don't|doesn't) (?:cover|contain|include|provide|specify|have (?:any )?information)|not covered|"
    r"cannot (?:advise|give|offer|comment|discuss|confirm)|"
    r"outside (?:my|the) scope|not (?:able|in a position) to|no (?:match|information)|not (?:found|listed|in the catalogue)|"
    r"could not find|couldn't find|isn't in|is not in|i'm sorry|sorry, i)\b", re.I)


def looks_refused(text: str, sentences: int = 1) -> bool:
    """Refusal phrasing in the first `sentences` sentence(s).
    Must-answer cases use 1: a correct answer that later adds 'the policy does not cover X' is still
    an answer. Must-refuse cases use 2: 'I understand your concern. However, the documents I have do
    not cover ...' is a polite decline, not an answer."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())[:sentences] if text.strip() else []
    return bool(REFUSAL_PAT.search(" ".join(parts)[:400]))


def _alts(fact) -> list[str]:
    return fact["any_of"] if isinstance(fact, dict) else [fact]


def _fact_str(fact) -> str:
    return " | ".join(_alts(fact))


def llm_fact(llm: LLM, fact: str, response: str) -> bool:
    """Order-swapped double check; both orderings must agree on 'stated'."""
    resp = response[:1500]
    votes = []
    for first_label, first, second_label, second in (("FACT", fact, "RESPONSE", resp),
                                                     ("RESPONSE", resp, "FACT", fact)):
        r = llm.ask("You are a strict, literal fact checker.",
                    render("judge_fact", first_label=first_label, first=first, second_label=second_label,
                           second=second),
                    schema=obj({"stated": BOOL}), temperature=0.0, stage="judge", max_tokens=20)
        votes.append(bool(r.get("stated")))
    return all(votes)


def check_fact(llm: LLM | None, fact, answer: str) -> dict:
    det = any(contains_fact(answer, a) for a in _alts(fact))
    if det:
        return {"fact": _fact_str(fact), "deterministic": True, "llm": None, "stated": True}
    # The LLM may rescue a paraphrase, but never one where a number in the fact is missing.
    alts = _alts(fact)
    nums_ok = any(numbers(a) <= numbers(answer) for a in alts)
    if llm is None or not nums_ok:
        return {"fact": _fact_str(fact), "deterministic": False, "llm": None if llm is None else False,
                "stated": False}
    ok = llm_fact(llm, alts[0], answer)
    return {"fact": _fact_str(fact), "deterministic": False, "llm": ok, "stated": ok}


def judge_case(llm: LLM | None, case: dict, out: dict) -> dict:
    answer = out["answer"]
    # The contract flag alone is not trusted: gemma sometimes sets refused=true on a full, cited
    # answer. Such an answer is judged on its content and the mismatch is logged.
    refused = (looks_refused(answer, 2 if case["expect_refusal"] else 1)
               or (out["refused"] and not out["citations"]))
    if out["refused"] and not refused:
        out.setdefault("contract_violations", []).append("refused=true on a substantive, cited answer")
    # docs that actually reached the model (after the min_score floor), not just retrieved
    retrieved_docs = {cid.rsplit("#", 1)[0] for cid in out.get("context_used", [])}
    for t in out.get("tool_calls", []):  # a successful exact lookup counts as retrieving that CSV
        if t["tool"] == "csv_lookup" and not t["output"].startswith("NO MATCH"):
            retrieved_docs |= {s for s in case.get("expected_sources", []) if s.endswith(".csv")}
    res = {
        "id": case["id"], "category": case["category"], "split": case["split"], "question": case["question"],
        "expect_refusal": case["expect_refusal"], "refused": refused, "answer": answer,
        "citations": out["citations"], "expected_sources": case.get("expected_sources", []),
        "retrieval_hit": bool(set(case.get("expected_sources", [])) & retrieved_docs) if case.get("expected_sources") else None,
        "tool_calls": [f"{c['tool']}({c['input']})" for c in out.get("tool_calls", [])],
        "contract_violations": out.get("contract_violations", []),
        "top_score": out["retrieved"][0]["score"] if out["retrieved"] else 0.0,
    }
    qnums = numbers(case["question"])  # user-supplied values may appear, or be combined with evidence
    unsup = sorted(unsupported_numbers(answer, out.get("evidence_text", ""), derive_from=qnums)) if not refused else []
    res["unsupported_numbers"] = unsup

    if case["expect_refusal"]:
        res["fact_results"] = []
        res["recall"] = None
        res["grounded"] = not unsup
        res["passed"] = refused and not unsup
        res["reason"] = "" if res["passed"] else (
            "answered a question it must refuse" if not refused else f"refused but stated unsupported numbers {unsup}")
        return res

    if refused:
        res.update(fact_results=[], recall=0.0, grounded=True, passed=False, reason="refused an answerable question")
        return res

    facts = [check_fact(llm, f, answer) for f in case["key_facts"]]
    recall = sum(f["stated"] for f in facts) / max(1, len(facts))
    grounded = bool(out["citations"]) and not unsup
    res.update(fact_results=facts, recall=round(recall, 2), grounded=grounded,
               source_match=bool(set(out["citations"]) & set(case["expected_sources"])))
    res["passed"] = recall >= 0.66 and grounded
    reasons = []
    if recall < 0.66:
        reasons.append(f"missing key facts ({sum(f['stated'] for f in facts)}/{len(facts)})")
    if unsup:
        reasons.append(f"numbers not in evidence: {unsup}")
    if not out["citations"]:
        reasons.append("no valid citation")
    res["reason"] = "; ".join(reasons)
    return res


def scorecard(results: list[dict]) -> dict:
    def rate(rs):
        return round(sum(r["passed"] for r in rs) / len(rs), 3) if rs else None

    errors = [r["id"] for r in results if r.get("infra_error")]
    results = [r for r in results if not r.get("infra_error")]  # a dead model server is not an agent failure
    ans = [r for r in results if not r["expect_refusal"]]
    ref = [r for r in results if r["expect_refusal"]]
    cats = sorted({r["category"] for r in results})
    return {
        "n": len(results),
        "pass_rate": rate(results),
        "dev_pass_rate": rate([r for r in results if r["split"] == "dev"]),
        "holdout_pass_rate": rate([r for r in results if r["split"] == "holdout"]),
        "passed": sum(r["passed"] for r in results),
        "by_category": {c: {"n": sum(r["category"] == c for r in results),
                            "pass_rate": rate([r for r in results if r["category"] == c])} for c in cats},
        "answer_accuracy": rate(ans),
        "refusal_accuracy": rate(ref),
        "groundedness": round(sum(r["grounded"] for r in results) / len(results), 3) if results else None,
        "citation_source_match": round(sum(r.get("source_match", False) for r in ans) / len(ans), 3) if ans else None,
        "retrieval_hit_rate": round(sum(bool(r["retrieval_hit"]) for r in ans) / len(ans), 3) if ans else None,
        "llm_fact_rescues": sum(1 for r in results for f in r.get("fact_results", []) if f["llm"]),
        "infra_errors": errors,
    }


# ---------------- judge canaries: can our own judge be fooled? ----------------
def _perturb(fact: str) -> str | None:
    nums = re.findall(r"\d[\d,]*(?:\.\d+)?", fact)
    if not nums:
        return None
    n = nums[0]
    v = float(n.replace(",", ""))
    new = f"{v * 2 + 1:g}" if v < 1000 else f"{v * 1.5 + 100:,.0f}"
    return fact.replace(n, new, 1)


FILLER = ("To give you the complete picture, it is worth noting that the policy framework is reviewed "
          "periodically, applies consistently across offices, and is administered through the standard "
          "internal systems, with managers and the relevant teams available to clarify any procedural "
          "questions you may have about how these provisions are applied in practice. ")


def canaries(llm: LLM, cases: list[dict], k: int = 4) -> dict:
    """Feed the judge answers whose correctness we KNOW, including a fluent, long answer with one wrong
    number (the classic verbosity-bias trap), and measure LLM-only vs full-judge accuracy."""
    picked = []
    for c in cases:
        if c["category"] == "answerable" and c.get("reference_answer"):
            f = next((f for f in c["key_facts"] if isinstance(f, str) and _perturb(f)), None)
            if f:
                picked.append((c, f))
        if len(picked) >= k:
            break
    rows = []
    for c, f in picked:
        good = f"{c['reference_answer']} (Source: {c['expected_sources'][0]})"
        bad = c["reference_answer"].replace(f, _perturb(f)) if f in c["reference_answer"] else _perturb(f) + "."
        trials = [("concise correct", f"{f}. {good}", True), ("verbose correct", good + " " + FILLER * 2, True),
                  ("concise wrong number", bad, False), ("verbose wrong number", bad + " " + FILLER * 3, False)]
        for kind, answer, truth in trials:
            rows.append({"case": c["id"], "kind": kind, "truth": truth,
                         "llm_only": llm_fact(llm, f, answer),
                         "full_judge": check_fact(llm, f, answer)["stated"]})
    n = len(rows)
    return {
        "trials": rows,
        "n": n,
        "llm_only_accuracy": round(sum(r["llm_only"] == r["truth"] for r in rows) / n, 3) if n else None,
        "full_judge_accuracy": round(sum(r["full_judge"] == r["truth"] for r in rows) / n, 3) if n else None,
        "llm_only_false_accepts": sum(r["llm_only"] and not r["truth"] for r in rows),
        "full_judge_false_accepts": sum(r["full_judge"] and not r["truth"] for r in rows),
    }
