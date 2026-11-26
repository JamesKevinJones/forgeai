"""Stage 7: the honest report. Numbers come straight from the artifacts; nothing is rounded up."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from .agent import compose_system
from .optimizer import MEANING, classify
from .textutil import numbers


def pct(x) -> str:
    return "n/a" if x is None else f"{x * 100:.0f}%"


def _cell(s: str, n: int = 110) -> str:
    s = " ".join(str(s).split()).replace("|", "/")
    return s if len(s) <= n else s[: n - 1] + "..."


def render(out: Path, req, defn, evalset, iterations, final_results, final_it, tournament, canary, meta,
           tool_log) -> str:
    cases = evalset["cases"]
    by_id = {c["id"]: c for c in cases}
    sc = next(x["scorecard"] for x in iterations if x["iteration"] == final_it)
    fails = [r for r in final_results if not r["passed"] and not r.get("infra_error")]
    infra = [r["id"] for r in final_results if r.get("infra_error")]
    pnums = numbers(compose_system(defn))
    L: list[str] = []
    add = L.append

    add(f"# ForgeAI report: {defn['name']}\n")
    add(f"**Final agent:** iteration {final_it} of {len(iterations) - 1} run. "
        f"**{sc['passed']}/{sc['n']} cases pass ({pct(sc['pass_rate'])})**: dev {pct(sc['dev_pass_rate'])}, "
        f"held-out {pct(sc['holdout_pass_rate'])}. Loop stopped because: {meta['stop_reason']}.\n")
    if infra:
        add(f"**{len(infra)} case(s) hit model-server errors and are excluded from every score:** {', '.join(infra)}.\n")
    add("Held-out cases were never shown to the optimizer, so the held-out number is the fairer estimate of how "
        "this agent does on questions nobody tuned it for. Model for every stage: "
        f"`{meta['model']}` (judge: `{meta['judge_model']}`).\n")

    # --- requirements & groundability
    add("## 1. Requirements and groundability\n")
    add(f"- **Purpose:** {req['purpose']}\n- **Audience:** {req['audience']}\n- **Tone:** {req['tone']}")
    add(f"- **Must answer:** {', '.join(req['must_answer_topics']) or '-'}")
    add(f"- **Must refuse:** {', '.join(req['must_refuse_topics']) or '-'}")
    if req.get("unsupported_topics"):
        add(f"- **Flagged by the groundability guard (brief asks, documents cannot support):** "
            f"{', '.join(req['unsupported_topics'])}. The agent declines these instead of guessing.")
    add(f"\nFull detail: [requirements.md](requirements.md)\n")

    # --- agent definition
    add("## 2. Generated agent\n")
    r = defn["retrieval"]
    add(f"Definition: [agent.json](agent.json). Retrieval: chunk {r['chunk_size']} words, overlap "
        f"{r['chunk_overlap']}, top_k {r['top_k']}, min_score {r['min_score']}, dense weight {r['alpha']}.\n")
    add("**Tool selection** (LLM proposes, deterministic gate decides):\n")
    add("| Tool | LLM proposed | Gate | Decision | Evidence |\n|---|---|---|---|---|")
    for t in tool_log:
        add(f"| {t['tool']} | {'yes' if t['llm_proposed'] else 'no'} | {'pass' if t['gate'] else 'fail'} | "
            f"{t['decision']} | {_cell(t['gate_evidence'], 90)} |")
    if defn["rules"]:
        add("\n**Rules added by the optimizer:**\n")
        for x in defn["rules"]:
            add(f"- {x['id']} (iteration {x['iteration']}, {x['category']}): {x['text']}")
    add("\n<details><summary>Final system prompt as the model sees it</summary>\n\n```text\n"
        + compose_system(defn) + "\n```\n</details>\n")

    if tournament:
        add("### Prompt tournament (dev split)\n")
        add("| Candidate style | Dev pass | Lint patches applied |\n|---|---|---|")
        for t in tournament:
            add(f"| {t['style']} | {t['passed']}/{t['n']} ({pct(t['dev_pass_rate'])}) | "
                f"{', '.join(t['lint_fixes']) or 'none'} |")
        add("")

    # --- eval set
    st = evalset["stats"]
    add("## 3. Generated eval set\n")
    add(f"{len(cases)} cases ([evalset.json](evalset.json)), generated from the documents by the prompts in "
        f"`src/forgeai/prompts/eval_*.md` plus CSV templates whose answers are computed in code.\n")
    splits = Counter((c["category"], c["split"]) for c in cases)
    add("| Category | Dev | Held-out |\n|---|---|---|")
    for cat in sorted({c["category"] for c in cases}):
        add(f"| {cat} | {splits[(cat, 'dev')]} | {splits[(cat, 'holdout')]} |")
    add(f"\nGenerator self-checks: {st['facts_dropped_not_in_source']} LLM-proposed key facts were dropped because "
        f"they did not appear in their source passage, {st.get('facts_dropped_restate_question', 0)} because they only "
        f"restated the question, and {st['cases_discarded']} candidate cases were discarded "
        "(no verifiable fact left, fact leaked into the question, or duplicate)."
        + (f" **Warning:** {st['warning']}." if st.get("warning") else "") + "\n")

    # --- scorecard
    add("## 4. Per-iteration scorecard\n")
    add("| Iter | Change(s) | Dev | Held-out | All | Answer acc. | Refusal acc. | Grounded | Kept |")
    add("|---|---|---|---|---|---|---|---|---|")
    for x in iterations:
        s = x["scorecard"]
        ch = "baseline" if x["iteration"] == 0 else "; ".join(_cell(c["change"], 70) for c in x["changes"])
        add(f"| {x['iteration']} | {ch} | {pct(s['dev_pass_rate'])} | {pct(s['holdout_pass_rate'])} | "
            f"{s['passed']}/{s['n']} | {pct(s['answer_accuracy'])} | {pct(s['refusal_accuracy'])} | "
            f"{pct(s['groundedness'])} | {'yes' if x['kept'] else 'reverted'} |")
    add("")
    for x in iterations[1:]:
        add(f"**Iteration {x['iteration']}.** Dev failures by category before the fix: "
            + ", ".join(f"{k} {len(v)} ({', '.join(v)})" for k, v in x.get("failure_buckets", {}).items()))
        for c in x["changes"]:
            add(f"- [{c['category']}] {c['change']}. Why: {c['why']}")
        if "dev_before" in x:
            add(f"- Dev {pct(x['dev_before'])} -> {pct(x['dev_after'])}, held-out {pct(x['holdout_before'])} -> "
                f"{pct(x['holdout_after'])}. Fixed: {', '.join(x['fixed_cases']) or 'none'}. "
                f"Broke: {', '.join(x['broken_cases']) or 'none'}. {'Kept.' if x['kept'] else 'Reverted.'}")
        add("")

    # --- what still fails
    add("## 5. What still fails, and why\n")
    if not fails:
        add("Every case passes. Treat that with suspicion: the eval set was written by the same small model, so "
            "it may simply be too easy. See the limitations below.\n")
    else:
        cats = Counter(classify(f, by_id[f["id"]], pnums) for f in fails)
        add(f"{len(fails)} of {len(final_results)} cases fail: "
            + ", ".join(f"{n} {k} ({MEANING[k]})" for k, n in cats.most_common()) + ".\n")
        add("| Case | Split | Kind | Failure class | Why it failed | Question | Agent said |")
        add("|---|---|---|---|---|---|---|")
        for f in fails:
            add(f"| {f['id']} | {f['split']} | {f['category']} | {classify(f, by_id[f['id']], pnums)} | {_cell(f['reason'], 60)} | "
                f"{_cell(f['question'], 70)} | {_cell(f['answer'], 90)} |")
        add("")

    # --- judge reliability
    add("## 6. Can the judge be trusted?\n")
    add(f"- Facts accepted by the deterministic matcher need no LLM. The LLM fact-check rescued "
        f"{sc['llm_fact_rescues']} paraphrased facts in the final run, each confirmed in both prompt orders.")
    if canary.get("n"):
        add(f"- **Judge canaries:** {canary['n']} answers with known truth (correct/wrong number x concise/padded "
            f"with filler). LLM-only judge accuracy {pct(canary['llm_only_accuracy'])} with "
            f"{canary['llm_only_false_accepts']} false accepts; full judge (deterministic + LLM) "
            f"{pct(canary['full_judge_accuracy'])} with {canary['full_judge_false_accepts']} false accepts. "
            "Details: [judge_canaries.json](judge_canaries.json).")
    add(f"- Answer citations matched the expected source document in {pct(sc['citation_source_match'])} of "
        f"answerable cases; the expected document reached the model in {pct(sc['retrieval_hit_rate'])}.\n")

    # --- limitations
    add("## 7. Limitations (read before trusting the numbers)\n")
    add("- The eval set, the agent and the judge all use the same small model. Deterministic checks (verbatim "
        "fact validation, number grounding, refusal detection) limit the damage, but cases the generator cannot "
        "imagine are not tested.")
    add(f"- The held-out split is small ({sum(c['split'] == 'holdout' for c in cases)} cases), so one case moves it "
        f"by {100 / max(1, sum(c['split'] == 'holdout' for c in cases)):.0f} points.")
    add("- 'Grounded' means every number in the answer appears in the retrieved evidence or tool output and at "
        "least one valid document is cited. A wrong claim with no numbers in it can still pass that check.")
    if any(c.get("volatile") for c in cases):
        add("- Date cases depend on the day the eval runs; their expected dates are recomputed only when the eval "
            "set is regenerated.")
    add("- Refusal is detected from the contract flag or refusal phrasing; an answer that half-refuses and then "
        "guesses is counted as an answer and judged on facts and grounding.\n")

    # --- cost
    b = meta["budget"]
    add("## 8. Cost of this run\n")
    add(f"{b['calls']} LLM calls, {b['total_tokens']:,} tokens, {b['llm_seconds']}s of model time, "
        f"{b['wall_seconds']}s wall clock (budget: {meta['budget_limits']['max_tokens'] or 'unlimited'} tokens).\n")
    add("| Stage | Calls | Tokens | Seconds |\n|---|---|---|---|")
    for k, v in b["by_stage"].items():
        add(f"| {k} | {v['calls']} | {v['tokens']:,} | {v['seconds']} |")
    return "\n".join(L) + "\n"
