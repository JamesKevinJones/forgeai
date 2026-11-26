"""Stage 6: critic-optimizer. Classify each dev failure, apply ONE targeted fix per failing category
(escalation ladder, never a full regeneration), re-run, keep or revert. Every change is logged.

Failure categories:
  retrieval_miss  - the right document never reached the model
  wrong_refusal   - the right document reached the model, yet it declined
  hallucination   - it stated things the evidence does not support, or answered what it must refuse
  prompt_defect   - evidence was there and it answered, but missed facts / broke the contract / ignored scope
"""
from __future__ import annotations

import copy
import re

from .agent import compose_system
from .llm import LLM, S, obj
from .prompts import render
from .textutil import contains_fact, numbers

MEANING = {
    "retrieval_miss": "the document holding the answer was not retrieved",
    "wrong_refusal": "the answer was in the retrieved excerpts but the assistant declined",
    "hallucination": "the assistant stated facts not in the evidence or answered something it must refuse",
    "prompt_defect": "the evidence was available but the answer missed key facts, lacked citations or ignored scope rules",
}
LADDERS = {
    "retrieval_miss": ["top_k_up", "min_score_down", "chunk_smaller", "more_lexical"],
    "wrong_refusal": ["critic_rule", "min_score_down", "critic_rule"],
    "hallucination": ["critic_rule", "min_score_up", "critic_rule"],
    "prompt_defect": ["critic_rule", "critic_rule", "critic_rule"],
}


def prompt_leak(r: dict, prompt_numbers: set[str]) -> set[str]:
    """Invented numbers that came from the agent's own prompt (e.g. an example citation)."""
    return set(r.get("unsupported_numbers") or []) & prompt_numbers


def classify(r: dict, case: dict, prompt_numbers: set[str] | None = None) -> str | None:
    if r["passed"]:
        return None
    if prompt_numbers and prompt_leak(r, prompt_numbers):
        return "prompt_defect"  # the prompt itself planted the number the agent repeated
    if case["expect_refusal"]:
        if not r["refused"]:
            if case["category"] in ("uncovered",) or case.get("not_found") or r["unsupported_numbers"]:
                return "hallucination"
            return "prompt_defect"  # answered an in-domain question the scope says to decline
        return "hallucination"  # refused, but still stated unsupported numbers
    if r["refused"]:
        return "wrong_refusal" if r["retrieval_hit"] else "retrieval_miss"
    if r["unsupported_numbers"]:
        return "hallucination"
    if r["recall"] is not None and r["recall"] < 0.66 and not r["retrieval_hit"]:
        return "retrieval_miss"
    return "prompt_defect"


def _leaks(rule: str, cases: list[dict]) -> list[str]:
    """Overfitting guard: a fix may not smuggle an eval answer into the prompt."""
    leaked = []
    for c in cases:
        for f in c.get("key_facts", []):
            alts = f["any_of"] if isinstance(f, dict) else [f]
            for a in alts:
                n = {x for x in numbers(a) if len(x) > 1}
                if (n and n & numbers(rule)) or contains_fact(rule, a, min_cov=0.9):
                    leaked.append(a)
    return leaked


def _critic_rule(llm: LLM, defn: dict, category: str, failures: list[tuple[dict, dict]]) -> tuple[str | None, str]:
    blocks = []
    for r, c in failures[:5]:
        need = "; ".join(f if isinstance(f, str) else f["any_of"][0] for f in c.get("key_facts", [])) or "(should decline)"
        blocks.append(f"- Question: {c['question']}\n  A correct response needed: {need}\n"
                      f"  The assistant said: {r['answer'][:300]}\n  Problem: {r['reason']}")
    for attempt in range(2):
        out = llm.ask("You are a meticulous prompt engineer.",
                      render("critic_rule", system_prompt=compose_system(defn)[:3000], category=category,
                             category_meaning=MEANING[category], failures="\n".join(blocks)),
                      schema=obj({"rule": S(400), "why": S(300)}), temperature=0.3 + 0.3 * attempt,
                      stage="optimize", max_tokens=250)
        rule = out["rule"].strip()
        leaked = _leaks(rule, [c for _, c in failures])
        backwards = wrong_direction(category, rule)
        if rule and not leaked and not backwards:
            return rule, out["why"]
    if backwards:
        return None, f"critic rule rejected: it pushes the wrong way for {category}: \"{rule}\""
    return None, f"critic rule rejected: it leaked eval answers {leaked[:2]} into the prompt"


def wrong_direction(category: str, rule: str) -> bool:
    """A fix for over-refusal must not tell the agent to decline more (gemma wrote exactly that once:
    'If the answer is not explicitly stated, decline the question' as a wrong_refusal fix)."""
    low = rule.lower().replace("’", "'")
    if category == "wrong_refusal":
        # Remove only the locally qualified phrase. A later instruction to decline
        # still matters, even if the first sentence encouraged answering.
        low = re.sub(r"\bbefore (?:considering|resorting to) (?:a )?(?:refusal|refusing|declining)\b", "", low)
        low = re.sub(r"\b(?:never|do not|don't) (?:refuse|decline)\b", "", low)
        return bool(re.search(r"\b(declin\w*|refus\w*|do not answer|don't answer)\b", low))
    return False


def apply_fix(llm: LLM, defn: dict, category: str, step: str, failures: list[tuple[dict, dict]],
              iteration: int) -> tuple[dict, str, str]:
    """Return (new definition, description of change, why)."""
    d = copy.deepcopy(defn)
    r = d["retrieval"]
    ids = [c["id"] for _, c in failures]
    if step == "top_k_up":
        old = r["top_k"]; r["top_k"] = min(10, old + 2)
        return d, f"retrieval.top_k {old} -> {r['top_k']}", f"expected document absent from context in {ids}"
    if step == "min_score_down":
        old = r["min_score"]; r["min_score"] = round(max(0.0, old - 0.1), 2)
        return d, f"retrieval.min_score {old} -> {r['min_score']}", f"relevant chunks filtered out by the score floor in {ids}"
    if step == "min_score_up":
        old = r["min_score"]; r["min_score"] = round(min(0.6, old + 0.07), 2)
        return d, f"retrieval.min_score {old} -> {r['min_score']}", f"weakly related chunks invited unsupported answers in {ids}"
    if step == "chunk_smaller":
        old = r["chunk_size"]; r["chunk_size"] = max(80, int(old * 0.7)); r["chunk_overlap"] = r["chunk_size"] // 4
        return d, f"retrieval.chunk_size {old} -> {r['chunk_size']}", f"answers diluted inside large chunks in {ids}"
    if step == "more_lexical":
        old = r["alpha"]; r["alpha"] = round(max(0.2, old - 0.2), 2)
        return d, f"retrieval.alpha (dense weight) {old} -> {r['alpha']}", f"exact terms/codes not matched semantically in {ids}"
    if step == "strip_prompt_numbers":
        from .generator import strip_invented_numbers
        planted = set().union(*(prompt_leak(f, numbers(compose_system(d))) for f, _ in failures))
        # allow every number in the prompt except the planted ones, so only those sentences go
        d["system_prompt"], removed = strip_invented_numbers(d["system_prompt"], numbers(d["system_prompt"]) - planted)
        d["rules"] = [x for x in d["rules"] if not (planted & numbers(x["text"]))]
        return d, (f"removed {len(removed)} prompt sentence(s) containing {sorted(planted)}: "
                   + " | ".join(removed)), f"the agent repeated numbers its own prompt planted, in {ids}"
    if step == "critic_rule":
        rule, why = _critic_rule(llm, d, category, failures)
        if rule is None:
            return defn, "no change", why
        rid = f"R{len(d['rules']) + 1}"
        d["rules"].append({"id": rid, "text": rule, "category": category, "iteration": iteration})
        return d, f"added prompt rule {rid}: \"{rule}\"", why
    raise ValueError(step)


def plan_fixes(dev_results: list[dict], cases_by_id: dict, ladder_pos: dict, max_fixes: int = 2,
               defn: dict | None = None):
    pnums = numbers(compose_system(defn)) if defn else set()
    buckets: dict[str, list] = {}
    for r in dev_results:
        cat = classify(r, cases_by_id[r["id"]], pnums)
        if cat:
            buckets.setdefault(cat, []).append((r, cases_by_id[r["id"]]))
    order = sorted(buckets, key=lambda k: -len(buckets[k]))
    plans = []
    # A planted number is the most specific diagnosis there is: fix it first, off-ladder.
    leaked = [(r, c) for r, c in buckets.get("prompt_defect", []) if prompt_leak(r, pnums)]
    if leaked:
        plans.append(("prompt_defect", "strip_prompt_numbers", leaked))
    for cat in order:
        if len(plans) >= max_fixes:
            break
        pos = ladder_pos.get(cat, 0)
        if pos >= len(LADDERS[cat]):
            continue
        plans.append((cat, LADDERS[cat][pos], buckets[cat]))
        ladder_pos[cat] = pos + 1
        if len(plans) >= max_fixes:
            break
    return plans, {k: [c["id"] for _, c in v] for k, v in buckets.items()}
