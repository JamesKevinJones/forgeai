"""The factory: brief + documents -> requirements -> agent -> evals -> critic/optimizer loop -> report."""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Callable

from . import evalgen, generator, guard, intake, judge, optimizer, report
from .agent import Agent
from .docs import load_folder
from .llm import LLM, Budget, BudgetExceeded
from .retrieval import Index, chunk_documents
from .textutil import numbers

MAX_ITERATIONS = 3


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def run_eval(agent: Agent, cases: list[dict], judge_llm: LLM, splits=("dev", "holdout"), label="") -> list[dict]:
    out = []
    sel = [c for c in cases if c["split"] in splits]
    for i, c in enumerate(sel, 1):
        err = None
        for attempt in range(2):  # the model server can restart under us (Ollama auto-update did, mid-run)
            try:
                ans = agent.answer(c["question"], stage="agent")
                err = None
                break
            except BudgetExceeded:
                raise
            except Exception as e:  # one broken case must not sink the whole run
                err = e
                time.sleep(20)
        if err is not None:
            res = {"id": c["id"], "category": c["category"], "split": c["split"], "question": c["question"],
                   "expect_refusal": c["expect_refusal"], "refused": False, "answer": f"(infra error: {err})",
                   "passed": False, "infra_error": True, "reason": f"infra error, excluded from scores: {err}",
                   "citations": [], "unsupported_numbers": [], "recall": None, "grounded": False,
                   "retrieval_hit": None, "fact_results": [], "tool_calls": [], "contract_violations": []}
            out.append(res)
            print(f"    {label} {i:>2}/{len(sel)} {c['id']:<8} ERROR (excluded) {err}", flush=True)
            continue
        res = judge.judge_case(judge_llm, c, ans)
        out.append(res)
        mark = "PASS" if res["passed"] else "fail"
        print(f"    {label} {i:>2}/{len(sel)} {c['id']:<8} {mark}  {res['reason'][:70]}", flush=True)
    return out


class Factory:
    def __init__(self, brief: str, docs_dir: str | Path, out_dir: str | Path, *, model: str, judge_model: str | None,
                 ask: Callable[[str, str], str] | None, approve: Callable[[Path], bool] | None,
                 budget: Budget, tournament: bool = True, requirements_path: Path | None = None,
                 eval_set_path: Path | None = None):
        self.brief = brief.strip()
        self.docs_dir = Path(docs_dir)
        self.out = Path(out_dir)
        self.model = model
        self.budget = budget
        self.llm = LLM(model, budget)
        self.judge_llm = LLM(judge_model or model, budget, seed=11)
        self.ask = ask
        self.approve = approve
        self.tournament = tournament
        self.requirements_path = requirements_path
        self.eval_set_path = eval_set_path
        self.meta: dict = {"model": model, "judge_model": judge_model or model, "events": []}

    def event(self, msg: str) -> None:
        log(msg)
        self.meta["events"].append(f"{time.strftime('%H:%M:%S')} {msg}")

    def _select_tools(self, req: dict, docs) -> tuple[list[dict], list[dict]]:
        human_text = "\n".join(x["answer"] for x in req.get("clarifications", [])
                               if x.get("source", "").startswith("requester"))
        tools, tool_log = generator.select_tools(self.llm, self.brief, human_text, docs)
        write(self.out / "tool_selection.json", tool_log)
        self.event(f"tools attached: {[t['name'] for t in tools] or 'none'}")
        return tools, tool_log

    # ---------------------------------------------------------------
    def build(self) -> dict:
        self.out.mkdir(parents=True, exist_ok=True)
        if any(self.out.iterdir()):
            raise SystemExit(f"Output directory is not empty: {self.out}. Choose a fresh run directory.")
        try:
            with (self.out / "brief.txt").open("x", encoding="utf-8") as brief_file:
                brief_file.write(self.brief + "\n")
        except FileExistsError as exc:
            raise SystemExit(f"Another build already started in {self.out}. Choose a fresh directory.") from exc
        docs, skipped = load_folder(self.docs_dir)
        if not docs:
            raise SystemExit(f"No readable documents in {self.docs_dir} (skipped: {skipped})")
        self.event(f"loaded {len(docs)} documents from {self.docs_dir} (skipped: {skipped or 'none'})")
        base_cfg = generator.retrieval_config(docs)
        chunks = chunk_documents(docs, base_cfg["chunk_size"], base_cfg["chunk_overlap"])
        index = Index(chunks, base_cfg["alpha"])

        # 1-2. intake + groundability guard (+ human checkpoint)
        if self.requirements_path:
            req = json.loads(Path(self.requirements_path).read_text(encoding="utf-8"))
            self.event(f"reusing requirements from {self.requirements_path}")
        else:
            self.event("intake: inventorying documents")
            inv = intake.inventory(self.llm, docs)
            qs = intake.clarify(self.llm, self.brief, inv)
            self.event(f"intake: {len(qs)} clarifying question(s) ({'unattended: defaults used' if self.ask is None else 'asking requester'})")
            qa = intake.interview(qs, self.ask)
            req = intake.requirements(self.llm, self.brief, inv, qa)
            # tools first: a topic an attached tool computes ("total order cost") is not a gap
            tools, tool_log = self._select_tools(req, docs)
            self.event(f"guard: checking {len(req['must_answer_topics'])} must-answer topics against the documents")
            req = guard.run(self.llm, index, req, [t["name"] for t in tools])
            if req["unsupported_topics"]:
                self.event(f"GROUNDABILITY WARNING: documents cannot support {req['unsupported_topics']}")
        write(self.out / "requirements.json", req)
        write(self.out / "requirements.md", intake.requirements_md(req))
        if self.approve is not None:
            if not self.approve(self.out / "requirements.json"):
                raise SystemExit("Requester did not approve the requirements; stopping before generation.")
            req = json.loads((self.out / "requirements.json").read_text(encoding="utf-8"))
            write(self.out / "requirements.md", intake.requirements_md(req))
            self.event("requirements approved by requester")

        # 3. agent generation
        if self.requirements_path or self.approve is not None:  # requirements may have changed
            tools, tool_log = self._select_tools(req, docs)
        styles = list(generator.STYLES) if self.tournament else ["rules"]
        corpus_numbers = set().union(*(numbers(d.text) for d in docs))
        candidates = generator.draft_prompts(self.llm, req, tools, styles, corpus_numbers)
        write(self.out / "prompt_candidates.json", candidates)
        base_defn = generator.definition(req, docs, self.docs_dir, self.out, tools, candidates[0]["system_prompt"], self.model)

        # 4. eval set
        if self.eval_set_path:
            evalset = json.loads(Path(self.eval_set_path).read_text(encoding="utf-8"))
            self.event(f"reusing eval set {self.eval_set_path} ({len(evalset['cases'])} cases)")
        else:
            self.event("evalgen: generating test cases from the documents")
            cases, stats = evalgen.generate(self.llm, req, docs, chunks, index, [t["name"] for t in tools])
            evalset = {"generated_at": time.strftime("%Y-%m-%d %H:%M"), "stats": stats, "cases": cases}
            write(self.out / "evalset.json", evalset)
            self.event(f"evalgen: {stats['total_cases']} cases {stats['by_category']}")
        cases = evalset["cases"]
        by_id = {c["id"]: c for c in cases}

        # prompt tournament on the dev split
        tournament = []
        if len(candidates) > 1:
            for cand in candidates:
                d = copy.deepcopy(base_defn)
                d["system_prompt"] = cand["system_prompt"]
                self.event(f"tournament: evaluating '{cand['style']}' prompt on dev split")
                res = run_eval(Agent(d, self.out, self.llm, docs), cases, self.judge_llm, ("dev",), cand["style"])
                tournament.append({"style": cand["style"], "dev_pass_rate": judge.scorecard(res)["pass_rate"],
                                   "passed": sum(r["passed"] for r in res), "n": len(res),
                                   "lint_fixes": cand["lint_fixes"]})
            best = max(range(len(candidates)), key=lambda i: (tournament[i]["dev_pass_rate"], -i))
            base_defn["system_prompt"] = candidates[best]["system_prompt"]
            self.event(f"tournament winner: '{candidates[best]['style']}' "
                       f"({tournament[best]['passed']}/{tournament[best]['n']} dev)")
            write(self.out / "prompt_tournament.json", tournament)

        # 5-6. baseline + critic/optimizer loop
        iterations, change_log = [], []
        defn = base_defn
        self.event("iteration 0: baseline eval (dev + holdout)")
        results = run_eval(Agent(defn, self.out, self.llm, docs), cases, self.judge_llm, label="it0")
        sc = judge.scorecard(results)
        iterations.append({"iteration": 0, "scorecard": sc, "changes": [], "kept": True})
        write(self.out / "iterations" / "iter0_agent.json", defn)
        write(self.out / "iterations" / "iter0_results.json", results)
        best = (defn, results, sc, 0)
        ladder: dict = {}
        stop_reason = "max iterations reached"
        no_gain = 0
        for it in range(1, MAX_ITERATIONS + 1):
            cur_defn, cur_results, cur_sc, _ = best
            dev = [r for r in cur_results if r["split"] == "dev" and not r.get("infra_error")]
            if all(r["passed"] for r in dev):
                stop_reason = "all dev cases pass"
                break
            plans, buckets = optimizer.plan_fixes(dev, by_id, ladder, defn=cur_defn)
            if not plans:
                stop_reason = "no untried fixes left for the remaining failure categories"
                break
            try:
                new_defn, changes = cur_defn, []
                for cat, step, fails in plans:
                    new_defn, what, why = optimizer.apply_fix(self.llm, new_defn, cat, step, fails, it)
                    changes.append({"category": cat, "step": step, "change": what, "why": why,
                                    "addresses": [c["id"] for _, c in fails]})
                    self.event(f"iteration {it}: [{cat}] {what}")
                if all(c["change"] == "no change" for c in changes):
                    iterations.append({"iteration": it, "scorecard": cur_sc, "changes": changes, "kept": False,
                                       "failure_buckets": buckets, "note": "no applicable change"})
                    no_gain += 1
                    continue
                results = run_eval(Agent(new_defn, self.out, self.llm, docs), cases, self.judge_llm, label=f"it{it}")
            except BudgetExceeded as e:
                stop_reason = f"budget exhausted ({e})"
                self.event(stop_reason)
                break
            sc = judge.scorecard(results)
            before_dev = cur_sc["dev_pass_rate"]
            # Keep a change only if it strictly improves dev: a change with no measured gain only adds
            # prompt complexity (and the held-out split, which we never select on, may pay for it).
            kept = sc["dev_pass_rate"] > before_dev
            fixed = sorted(r["id"] for r in results if r["passed"] and not next(
                x for x in cur_results if x["id"] == r["id"])["passed"])
            broke = sorted(r["id"] for r in results if not r["passed"] and next(
                x for x in cur_results if x["id"] == r["id"])["passed"])
            entry = {"iteration": it, "changes": changes, "failure_buckets": buckets,
                     "dev_before": before_dev, "dev_after": sc["dev_pass_rate"],
                     "holdout_before": cur_sc["holdout_pass_rate"], "holdout_after": sc["holdout_pass_rate"],
                     "fixed_cases": fixed, "broken_cases": broke, "kept": kept, "scorecard": sc}
            iterations.append(entry)
            change_log.append(entry)
            write(self.out / "iterations" / f"iter{it}_agent.json", new_defn)
            write(self.out / "iterations" / f"iter{it}_results.json", results)
            self.event(f"iteration {it}: dev {before_dev} -> {sc['dev_pass_rate']}, holdout "
                       f"{cur_sc['holdout_pass_rate']} -> {sc['holdout_pass_rate']} "
                       f"({'kept' if kept else 'REVERTED'})")
            gain = sc["dev_pass_rate"] - before_dev
            if kept:
                best = (new_defn, results, sc, it)
            no_gain = no_gain + 1 if gain <= 0 else 0
            if no_gain >= 2:
                stop_reason = "two iterations in a row did not improve dev score (stopped paying for itself)"
                break
            if self.budget.max_tokens and self.budget.tokens > 0.85 * self.budget.max_tokens:
                stop_reason = "less than 15% of the token budget left"
                break

        final_defn, final_results, final_sc, final_it = best
        self.event(f"final agent = iteration {final_it}: dev {final_sc['dev_pass_rate']}, "
                   f"holdout {final_sc['holdout_pass_rate']} ({stop_reason})")
        write(self.out / "agent.json", final_defn)
        write(self.out / "final_results.json", final_results)

        # 7. judge canaries + honest report
        try:
            self.event("judge canaries: testing whether the judge can be fooled")
            canary = judge.canaries(self.judge_llm, cases)
        except BudgetExceeded:
            canary = {"n": 0, "note": "skipped: budget exhausted"}
        write(self.out / "judge_canaries.json", canary)
        self.meta.update({"stop_reason": stop_reason, "final_iteration": final_it, "budget": self.budget.summary(),
                          "budget_limits": {"max_tokens": self.budget.max_tokens, "max_seconds": self.budget.max_seconds}})
        write(self.out / "iteration_log.json", change_log)
        write(self.out / "scorecard.json", [{"iteration": x["iteration"], "kept": x["kept"], **x["scorecard"]}
                                            for x in iterations])
        write(self.out / "run_meta.json", self.meta)
        write(self.out / "report.md", report.render(self.out, req, final_defn, evalset, iterations, final_results,
                                                    final_it, tournament, canary, self.meta,
                                                    json.loads((self.out / "tool_selection.json").read_text())))
        self.event(f"done: {self.out / 'report.md'}")
        return {"final_iteration": final_it, "scorecard": final_sc}
