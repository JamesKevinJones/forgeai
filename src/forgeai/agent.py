"""Generic runtime for any ForgeAI agent definition (agent.json). Used by the chat CLI AND the evals,
so what gets evaluated is exactly what ships."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .docs import load_folder
from .llm import BOOL, LLM, STR, A, S, obj
from .prompts import render
from .retrieval import Index, chunk_documents
from .textutil import norm_number, numbers
from .tools import bind

OUTPUT_CONTRACT = obj({"answer": S(1500), "citations": A(S(120), 6), "refused": BOOL})
TOOL_INPUT = {"csv_lookup": "query", "calculator": "expression", "current_date": "add_days",
              "weather": "location"}


def request_prompt(question: str, tools) -> tuple[str, bool] | None:
    """Resolve simple capability and missing-input questions before retrieval suggests an unrelated item."""
    q = question.casefold().strip()
    # Route direct requests for live conditions only. Documented weather policies
    # and compound requests still go through normal retrieval.
    forecast = re.search(r"\b(?:what(?:'s| is| will| is going to be) (?:the )?weather|will it (?:rain|snow)|(?:give|show) me (?:the |a )?weather forecast)\b", q)
    if (forecast and "weather" not in tools and not re.search(
            r"\b(?:policy|procedure|agreement|document|report|surcharge|and|also)\b", q)):
        return "I cannot provide a live weather forecast with this agent's available tools.", True
    quote = re.search(r"\b(?:total (?:cost|price)|subtotal|quote)\b", q)
    generic_item = re.search(r"\b(?:a|an|some|unspecified) (?:catalog(?:ue)?d? )?(?:part|item|product)[?.!\s]*$", q)
    asks_method = re.search(r"\b(?:formula|method|how (?:do|can|should) (?:i|we|you) calculate)\b", q)
    if quote and generic_item and not asks_method and {"csv_lookup", "calculator"} <= tools.keys():
        if re.search(r"\b\d+\s+(?:units?|pieces?|items?|of)\b", q):
            return "Which catalogue item or part number should I use for that quantity?", False
        return "Which catalogue item or part number should I use, and how many units do you need?", False
    return None


def ungrounded_operands(expression: str, evidence: str) -> set[str]:
    """Numbers in a calculator expression that appear nowhere in the question, excerpts or earlier
    tool results. 1.12 is accepted when 12 (a percentage) is in evidence; 100 and 1 are structural.
    Without this, 'calculator(6 * 3.00 * 1.12)' turned an invented 3.00 into a 'grounded' 20.16."""
    ev = numbers(evidence)
    ev_dec = _decimals(evidence)
    expr_dec = _decimals(expression)
    out = set()
    for n in numbers(expression):
        if n in {"0", "1", "100"}:
            continue
        try:
            v = float(n)
        except ValueError:
            continue
        pct = {f"{(v - 1) * 100:g}", f"{v * 100:g}", f"{(1 - v) * 100:g}"} if v < 2 else set()
        if pct & ev:
            continue
        # A number written as a decimal (3.00) looks like a price, so it must match a decimal in
        # the evidence. A bare '3' somewhere in the excerpts ('3 months') does not ground it.
        if n in expr_dec and n not in ev_dec:
            out.add(n)
            continue
        if n not in ev:
            out.add(n)
    return out


def _decimals(text: str) -> set[str]:
    return {norm_number(m) for m in re.findall(r"\d+\.\d+", text.replace(",", ""))}


def compose_system(defn: dict) -> str:
    """The system prompt the model actually sees: generated prompt + optimizer rules."""
    parts = [defn["system_prompt"].strip()]
    rules = [r["text"] for r in defn.get("rules", [])]
    if rules:
        parts.append("Additional rules:\n" + "\n".join(f"- {r}" for r in rules))
    parts.append(f'When you decline, say: "{defn["refusal_message"]}" and briefly why.')
    return "\n\n".join(parts)


class Agent:
    def __init__(self, defn: dict, base_dir: str | Path, llm: LLM | None = None, docs=None):
        self.defn = defn
        self.base = Path(base_dir)
        self.llm = llm or LLM(defn.get("model", "gemma3:4b"))
        if docs is None:
            docs, _ = load_folder((self.base / defn["knowledge"]["docs_dir"]).resolve())
        self.docs = docs
        self.rebuild_index()
        self.tools = bind([t["name"] for t in defn.get("tools", [])], docs)

    @classmethod
    def load(cls, path: str | Path, llm: LLM | None = None) -> "Agent":
        path = Path(path)
        return cls(json.loads(path.read_text(encoding="utf-8")), path.parent, llm)

    def rebuild_index(self) -> None:
        r = self.defn["retrieval"]
        self.chunks = chunk_documents(self.docs, r["chunk_size"], r["chunk_overlap"])
        self.index = Index(self.chunks, alpha=r.get("alpha", 0.6))

    # ------------------------------------------------------------------
    def _plan_tools(self, question: str, context: str, stage: str) -> list[dict]:
        if not self.tools:
            return []
        tool_desc = "\n".join(
            f"- {t.name}: {t.description} | input = {t.args[TOOL_INPUT[t.name]]}" for t in self.tools.values()
        )
        names = list(self.tools)
        calls_done: list[dict] = []
        for _round in range(2):  # round 2 lets the calculator use a looked-up value
            results = "\n".join(f"{c['tool']}({c['input']!r}) -> {c['output']}" for c in calls_done) or "(none)"
            plan = self.llm.ask(
                "You plan tool calls for an assistant. Be minimal.",
                render("runtime_planner", question=question, context=context[:3500], results=results,
                       tools=tool_desc),
                schema=obj({"calls": A(obj({"tool": {"type": "string", "enum": names}, "input": S(300)}), 3)}),
                temperature=0.0, stage=stage, max_tokens=300,
            )
            new = [c for c in plan.get("calls", [])[:3]
                   if c.get("tool") in self.tools and (c["tool"], c.get("input")) not in
                   {(d["tool"], d["input"]) for d in calls_done}]
            if not new:
                break
            for c in new:
                fn = self.tools[c["tool"]].fn
                if c["tool"] == "calculator":
                    seen = question + "\n" + context + "\n" + "\n".join(d["output"] for d in calls_done)
                    bad = ungrounded_operands(c.get("input", ""), seen)
                    if bad:
                        calls_done.append({"tool": "calculator", "input": c.get("input", ""),
                                           "output": f"REJECTED: the number(s) {sorted(bad)} do not appear in the "
                                                     "question, excerpts or tool results. Use only those numbers."})
                        continue
                try:
                    out = fn(**{TOOL_INPUT[c["tool"]]: c.get("input", "")})
                except Exception as e:  # a tool failure must reach the model, not crash the run
                    out = f"ERROR: {e}"
                calls_done.append({"tool": c["tool"], "input": c.get("input", ""), "output": str(out)[:1500]})
        return calls_done

    def answer(self, question: str, history: list[tuple[str, str]] | None = None, stage: str = "agent") -> dict:
        prompt = request_prompt(question, self.tools)
        if prompt:
            message, refused = prompt
            return {"answer": message, "refused": refused, "needs_clarification": not refused,
                    "citations": [], "tool_calls": [], "retrieved": [], "context_used": [],
                    "evidence_text": "", "contract_violations": []}
        r = self.defn["retrieval"]
        query = question if not history else f"{history[-1][0]} {question}"
        hits = self.index.search(query, top_k=r["top_k"])
        kept = [h for h in hits if h.score >= r.get("min_score", 0.0)]
        context = "\n\n".join(f"[{h.chunk.doc}] {h.chunk.text}" for h in kept) or "(no relevant excerpts found)"
        calls = self._plan_tools(question, context, stage)
        results = "\n".join(f"{c['tool']}({c['input']!r}) -> {c['output']}" for c in calls) or "(none)"
        hist = ""
        if history:
            hist = "Earlier in this conversation:\n" + "\n".join(f"User: {q}\nYou: {a}" for q, a in history[-2:]) + "\n\n"
        example_doc = kept[0].chunk.doc if kept else (self.docs[0].name if self.docs else "policy.pdf")
        out = self.llm.ask(
            compose_system(self.defn),
            render("runtime_answer", history=hist, question=question, context=context, results=results,
                   example_doc=example_doc),
            schema=OUTPUT_CONTRACT, temperature=0.1, stage=stage, max_tokens=700,
        )
        # Contract enforcement: a citation must name a document we actually showed the model.
        allowed = {h.chunk.doc for h in kept} | (
            {d.name for d in self.docs if d.kind == "csv"} if any(c["tool"] == "csv_lookup" for c in calls) else set())
        cites = [c for c in out.get("citations", []) if c in allowed]
        violations = [f"cited unseen document {c!r}" for c in out.get("citations", []) if c not in allowed]
        if not out.get("refused") and not cites:
            violations.append("answered without a valid citation")
        return {
            "answer": out.get("answer", "").strip(),
            "citations": cites,
            "refused": bool(out.get("refused")),
            "tool_calls": calls,
            "retrieved": [{"id": h.chunk.id, "doc": h.chunk.doc, "score": round(h.score, 3)} for h in hits],
            "context_used": [h.chunk.id for h in kept],
            "evidence_text": context + "\n" + results,
            "contract_violations": violations,
        }
