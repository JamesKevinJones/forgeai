"""Regression mode: documents changed -> regenerate the agent from the SAME requirements, re-run the
OLD eval set, and separate real regressions from expectations the new documents made stale."""
from __future__ import annotations

import json
from pathlib import Path

from .docs import load_folder
from .factory import Factory, write
from .llm import Budget
from .textutil import contains_fact


def regress(old_run: Path, new_docs: Path, out: Path, model: str, budget_tokens: int) -> None:
    brief = (old_run / "brief.txt").read_text(encoding="utf-8")
    old_results = {r["id"]: r for r in json.loads((old_run / "final_results.json").read_text(encoding="utf-8"))}
    cases = json.loads((old_run / "evalset.json").read_text(encoding="utf-8"))["cases"]
    f = Factory(brief, new_docs, out, model=model, judge_model=None, ask=None, approve=None,
                budget=Budget(max_tokens=budget_tokens), tournament=False,
                requirements_path=old_run / "requirements.json", eval_set_path=old_run / "evalset.json")
    f.build()
    new_results = {r["id"]: r for r in json.loads((out / "final_results.json").read_text(encoding="utf-8"))}
    docs, _ = load_folder(new_docs)
    corpus = "\n".join(d.text for d in docs)

    rows = []
    for c in cases:
        o, n = old_results.get(c["id"]), new_results.get(c["id"])
        if not o or not n:
            continue
        facts = [x if isinstance(x, str) else x["any_of"][0] for x in c.get("key_facts", [])]
        stale = [x for x in facts if not contains_fact(corpus, x)]
        if o["passed"] and not n["passed"]:
            status = "STALE EXPECTATION (fact no longer in documents)" if stale else "REGRESSION"
        elif not o["passed"] and n["passed"]:
            status = "fixed"
        else:
            status = "unchanged pass" if n["passed"] else "unchanged fail"
        rows.append({"id": c["id"], "status": status, "question": c["question"], "stale_facts": stale,
                     "new_reason": n["reason"], "new_answer": n["answer"][:200]})
    write(out / "regression.json", rows)
    lines = [f"# Regression report\n", f"Old run: `{old_run}`. New documents: `{new_docs}`. "
             "Same requirements and the same eval set, agent regenerated from the new documents.\n",
             "| Status | Count |", "|---|---|"]
    for s in sorted({r["status"] for r in rows}):
        lines.append(f"| {s} | {sum(r['status'] == s for r in rows)} |")
    lines += ["", "| Case | Status | Question | Stale facts | New failure reason |", "|---|---|---|---|---|"]
    for r in rows:
        if r["status"] not in ("unchanged pass",):
            lines.append(f"| {r['id']} | {r['status']} | {r['question'][:80]} | {'; '.join(r['stale_facts']) or '-'} | {r['new_reason'][:80]} |")
    write(out / "regression.md", "\n".join(lines) + "\n")
    print(f"Regression report: {out / 'regression.md'}")
