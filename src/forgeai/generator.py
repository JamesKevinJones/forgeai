"""Stage 3: requirements + documents -> declarative agent definition.

LLM-written parts (system prompt, tool proposal) are always passed through deterministic checks:
the tool gate (tools.gate) and a prompt linter that patches in any missing safety clause and logs it.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .agent import OUTPUT_CONTRACT
from .docs import Document
from .llm import LLM, STR, A, S, obj
from .prompts import render
from .textutil import numbers, token_coverage
from .tools import REGISTRY, gate

STYLES = {
    "rules": "Short and strict: a role line, then numbered rules.",
    "persona": "Warm and conversational: describe the assistant as a helpful colleague, with clear boundaries.",
    "procedure": "Procedural: tell the assistant the exact steps to follow for every question (find, check, answer or decline).",
}


def retrieval_config(docs: list[Document]) -> dict:
    """Heuristic starting point from corpus stats; the optimizer tunes it from eval failures."""
    prose = [d for d in docs if d.kind != "csv"]
    avg = sum(d.words for d in prose) / max(1, len(prose))
    size = 160 if avg < 1500 else 220
    has_csv = any(d.kind == "csv" for d in docs)
    return {"chunk_size": size, "chunk_overlap": size // 4, "top_k": 6 if has_csv else 5,
            "min_score": 0.25, "alpha": 0.6}


def select_tools(llm: LLM, brief: str, human_text: str, docs: list[Document]) -> tuple[list[dict], list[dict]]:
    """LLM proposes; the gate decides. Gate text = brief + the requester's own answers only, so
    LLM-written requirement text cannot talk the factory into a tool."""
    listing = "\n".join(f"- {t.name}: {t.description}" for t in REGISTRY.values())
    has_csv = any(d.kind == "csv" for d in docs)
    prop = llm.ask(
        "You select tools conservatively.",
        render("tool_select", brief=brief, has_csv=has_csv, tools=listing),
        schema=obj({"tools": A(obj({"name": {"type": "string", "enum": list(REGISTRY)},
                                    "justification": S(300)}), len(REGISTRY))}),
        temperature=0.0, stage="generate",
    )
    proposed = {t["name"]: t["justification"] for t in prop.get("tools", [])}
    text = brief + "\n" + human_text
    chosen, log = [], []
    for name in REGISTRY:
        ok, evidence = gate(name, text, docs)
        if name in proposed and ok:
            decision = "attached (LLM proposed, gate confirmed)"
        elif name in proposed:
            decision = "REJECTED (LLM proposed, gate found no need)"
        elif ok:
            decision = "attached (gate found a clear need the LLM missed)"
        else:
            decision = "not attached"
        if decision.startswith("attached"):
            chosen.append({"name": name, "reason": evidence})
        log.append({"tool": name, "llm_proposed": name in proposed,
                    "llm_justification": proposed.get(name, ""), "gate": ok, "gate_evidence": evidence,
                    "decision": decision})
    return chosen, log


def strip_invented_numbers(prompt: str, corpus_numbers: set[str]) -> tuple[str, list[str]]:
    """Remove sentences that contain numbers found in no document. A generated prompt once said
    'For example: According to Policy Document 12.3, Section 4' and the agent then cited the
    non-existent 'Policy 12.3' in its answers."""
    removed: list[str] = []
    out_lines = []
    for line in prompt.splitlines():
        keep = []
        for s in re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"'”)])\s+", line):
            bad = {n for n in numbers(s) if n not in corpus_numbers and n not in {"0", "1", "2", "3"}}
            if bad:
                removed.append(f"{s.strip()[:80]} [{', '.join(sorted(bad))}]")
            else:
                keep.append(s)
        if keep or not line.strip():
            out_lines.append(" ".join(keep))
    return "\n".join(out_lines), removed


def lint_prompt(prompt: str, req: dict, tools: list[dict], corpus_numbers: set[str] | None = None) -> tuple[str, list[str]]:
    """Deterministic floor under an LLM-written prompt: patch in what is missing, report each patch."""
    fixes: list[str] = []
    if corpus_numbers is not None:
        prompt, removed = strip_invented_numbers(prompt, corpus_numbers)
        if removed:
            fixes.append(f"removed {len(removed)} sentence(s) with numbers that appear in no document: "
                         + " | ".join(removed))
    low = prompt.lower()
    add: list[str] = []
    if "section" in low or "clause" in low:
        add.append("Only mention a section number, clause or policy code if it appears in the excerpt; never invent one.")
        fixes.append("added no-invented-references rule")
    if not (("only" in low) and any(w in low for w in ("excerpt", "document", "provided", "context"))):
        add.append("Answer ONLY from the provided document excerpts and tool results. Never use general knowledge.")
        fixes.append("added grounding rule")
    if not any(w in low for w in ("cite", "citation", "source")):
        add.append("Name the source document for every fact you state.")
        fixes.append("added citation rule")
    missing_refuse = [t for t in req["must_refuse_topics"] if token_coverage(t, prompt) < 0.6]
    if missing_refuse:
        add.append("Decline questions about: " + "; ".join(missing_refuse) + ".")
        fixes.append(f"added {len(missing_refuse)} missing refuse topic(s)")
    missing_unsup = [t for t in req.get("unsupported_topics", []) if token_coverage(t, prompt) < 0.6]
    if missing_unsup:
        add.append("The documents do not cover: " + "; ".join(missing_unsup)
                   + ". If asked, say the documents do not cover it and suggest contacting the responsible team.")
        fixes.append(f"added {len(missing_unsup)} uncovered topic(s)")
    if tools and not any(t["name"].replace("_", " ") in low or t["name"] in low for t in tools):
        add.append("Use your tools (" + ", ".join(t["name"] for t in tools)
                   + ") for exact lookups, arithmetic and dates instead of estimating.")
        fixes.append("added tool-use rule")
    if add:
        prompt = prompt.rstrip() + "\n\n" + "\n".join(add)
    return prompt, fixes


def draft_prompts(llm: LLM, req: dict, tools: list[dict], styles: list[str],
                  corpus_numbers: set[str] | None = None) -> list[dict]:
    req_view = {k: req[k] for k in ("agent_name", "purpose", "audience", "tone", "must_answer_topics",
                                     "must_refuse_topics", "answer_style")}
    out = []
    for s in styles:
        r = llm.ask(
            "You are an expert prompt engineer.",
            render("system_prompt", requirements=req_view, unsupported=req.get("unsupported_topics") or "(none)",
                   tools=", ".join(t["name"] for t in tools) or "none", style=STYLES[s]),
            schema=obj({"system_prompt": S(3000)}), temperature=0.4, stage="generate", max_tokens=900,
        )
        prompt, fixes = lint_prompt(r["system_prompt"], req, tools, corpus_numbers)
        out.append({"style": s, "system_prompt": prompt, "lint_fixes": fixes})
    return out


def definition(req: dict, docs: list[Document], docs_dir: Path, out_dir: Path, tools: list[dict],
               system_prompt: str, model: str) -> dict:
    return {
        "forgeai_version": "0.1",
        "name": req["agent_name"],
        "purpose": req["purpose"],
        "audience": req["audience"],
        "model": model,
        "system_prompt": system_prompt,
        "rules": [],
        "retrieval": retrieval_config(docs),
        "tools": tools,
        "output_contract": {
            "schema": OUTPUT_CONTRACT,
            "rules": ["citations must be document file names that were shown to the model",
                      "refused=true whenever the assistant declines",
                      "every substantive non-refused answer must carry at least one valid citation; a request for missing inputs makes no factual claim"],
        },
        "refusal_message": "Sorry, I can't help with that from the documents I have.",
        "refuse_topics": req["must_refuse_topics"],
        "uncovered_topics": req.get("unsupported_topics", []),
        "knowledge": {"docs_dir": os.path.relpath(docs_dir.resolve(), out_dir.resolve()).replace("\\", "/"),
                      "files": [d.name for d in docs]},
    }
