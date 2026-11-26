"""forgeai build | chat | eval | regress"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .llm import DEFAULT_MODEL, LLM, Budget


def _read_brief(s: str) -> str:
    p = Path(s)
    return p.read_text(encoding="utf-8") if p.exists() else s


def _ask_cli(question: str, default: str) -> str:
    print(f"\n? {question}\n  (Enter to accept: {default})")
    try:
        return input("> ")
    except EOFError:
        return ""


def _scripted(answers):
    """Scripted requester for reproducible demos, since the questions are generated and not known in
    advance. answers.json is a list of {"match": [regex, ...], "answer": "..."}: each question gets the
    unused answer whose patterns (whole-word, case-insensitive) match it most often. Unmatched
    questions get "" so the default is taken and recorded as such. A plain list of strings answers in order."""
    import re

    if answers and isinstance(answers[0], str):
        it = iter(answers)
        return lambda q, d: next(it, "")
    used: set[int] = set()

    def ask(q: str, d: str) -> str:
        scores = [(sum(bool(re.search(rf"\b(?:{p})\b", q, re.I)) for p in a["match"]), i)
                  for i, a in enumerate(answers) if i not in used]
        best = max(scores, default=(0, -1))
        if best[0] == 0:
            print(f"\n? {q}\n> (default) {d}")
            return ""
        used.add(best[1])
        ans = answers[best[1]]["answer"]
        print(f"\n? {q}\n> {ans}  [scripted]")
        return ans

    ask.scripted = True
    return ask


def _approve_cli(path: Path) -> bool:
    md = path.with_suffix(".md")
    print(f"\n--- Requirements written to {md} ---\n")
    print(md.read_text(encoding="utf-8"))
    while True:
        try:
            a = input("Approve these requirements? [y]es / [e]dit JSON then continue / [n]o: ").strip().lower()
        except EOFError:
            return True
        if a in ("", "y", "yes"):
            return True
        if a in ("n", "no"):
            return False
        if a.startswith("e"):
            if os.name == "nt":
                os.startfile(path)  # opens the JSON in the default editor
            input(f"Edit {path}, save it, then press Enter...")
            json.loads(path.read_text(encoding="utf-8"))  # fail loudly on a broken edit
            return True


def cmd_build(a) -> None:
    from .factory import Factory

    ask = None
    if not a.unattended:
        if a.answers:
            ask = _scripted(json.loads(Path(a.answers).read_text(encoding="utf-8")))
        elif sys.stdin.isatty():
            ask = _ask_cli
    approve = _approve_cli if (not a.unattended and not a.no_checkpoint and sys.stdin.isatty()) else None
    budget = Budget(max_tokens=a.budget_tokens, max_seconds=a.budget_minutes * 60)
    f = Factory(_read_brief(a.brief), a.docs, a.out, model=a.model, judge_model=a.judge_model, ask=ask,
                approve=approve, budget=budget, tournament=not a.no_tournament)
    res = f.build()
    sc = res["scorecard"]
    print(f"\nFinal: {sc['passed']}/{sc['n']} pass (dev {sc['dev_pass_rate']}, holdout {sc['holdout_pass_rate']}). "
          f"Report: {Path(a.out) / 'report.md'}\nChat:   forgeai chat {Path(a.out) / 'agent.json'}")


def cmd_chat(a) -> None:
    from .agent import Agent

    agent = Agent.load(a.agent)
    d = agent.defn
    print(f"{d['name']}: {d['purpose']}\nTools: {[t['name'] for t in d['tools']] or 'none'}. Type /quit to exit.\n")
    history: list[tuple[str, str]] = []
    while True:
        try:
            q = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q in ("/quit", "/exit"):
            break
        out = agent.answer(q, history)
        print(f"\nagent> {out['answer']}")
        if out["citations"]:
            print(f"        sources: {', '.join(out['citations'])}")
        for c in out["tool_calls"]:
            print(f"        tool: {c['tool']}({c['input']!r}) -> {c['output'][:120]}")
        if a.debug:
            print(f"        retrieved: {[(r['id'], r['score']) for r in out['retrieved']]}")
        print()
        history.append((q, out["answer"]))


def cmd_eval(a) -> None:
    from .agent import Agent
    from .factory import run_eval
    from .judge import scorecard

    agent = Agent.load(a.agent)
    cases = json.loads(Path(a.evalset).read_text(encoding="utf-8"))["cases"]
    res = run_eval(agent, cases, LLM(a.judge_model or agent.defn.get("model", DEFAULT_MODEL)))
    sc = scorecard(res)
    print(json.dumps(sc, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps({"scorecard": sc, "results": res}, indent=2), encoding="utf-8")


def cmd_regress(a) -> None:
    from .regression import regress

    regress(Path(a.run), Path(a.docs), Path(a.out), a.model, a.budget_tokens)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="forgeai", description="The agent that builds agents.")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="brief + documents -> tested agent + report")
    b.add_argument("--brief", required=True, help="path to a brief file, or the brief text itself")
    b.add_argument("--docs", required=True, help="folder of PDF / Markdown / text / CSV documents")
    b.add_argument("--out", required=True, help="run folder to write all artifacts into")
    b.add_argument("--unattended", action="store_true", help="no questions, no checkpoint: defaults are used and recorded")
    b.add_argument("--answers", help="JSON list of answers to the clarifying questions, in order")
    b.add_argument("--no-checkpoint", action="store_true", help="skip the requirements approval step")
    b.add_argument("--no-tournament", action="store_true", help="draft one system prompt instead of three")
    b.add_argument("--model", default=DEFAULT_MODEL)
    b.add_argument("--judge-model", default=None, help="different model for the judge (defends self-preference)")
    b.add_argument("--budget-tokens", type=int, default=2_500_000)
    b.add_argument("--budget-minutes", type=float, default=150)
    b.set_defaults(fn=cmd_build)

    c = sub.add_parser("chat", help="chat with any generated agent definition")
    c.add_argument("agent", help="path to agent.json")
    c.add_argument("--debug", action="store_true")
    c.set_defaults(fn=cmd_chat)

    e = sub.add_parser("eval", help="run an eval set against an agent definition")
    e.add_argument("agent")
    e.add_argument("--evalset", required=True)
    e.add_argument("--judge-model", default=None)
    e.add_argument("--out")
    e.set_defaults(fn=cmd_eval)

    r = sub.add_parser("regress", help="documents changed: rebuild the agent, re-run the OLD eval set, report what broke")
    r.add_argument("--run", required=True, help="previous run folder (requirements.json, evalset.json, final_results.json)")
    r.add_argument("--docs", required=True, help="the changed document folder")
    r.add_argument("--out", required=True)
    r.add_argument("--model", default=DEFAULT_MODEL)
    r.add_argument("--budget-tokens", type=int, default=1_500_000)
    r.set_defaults(fn=cmd_regress)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
