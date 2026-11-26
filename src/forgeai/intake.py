"""Stage 1: inspect the documents, interview the requester (<=5 questions), write requirements."""
from __future__ import annotations

import json
from typing import Callable

from .docs import Document
from .llm import LLM, STR, STRS, A, S, obj
from .prompts import render
from .textutil import token_coverage

MAX_QUESTIONS = 5
AskFn = Callable[[str, str], str]  # (question, default) -> answer


def inventory(llm: LLM, docs: list[Document]) -> list[dict]:
    out = []
    for d in docs:
        text = d.text[:6000]
        r = llm.ask(
            "You catalogue documents precisely.",
            render("inventory", name=d.name, kind=d.kind, text=text),
            schema=obj({"summary": STR, "topics": STRS}),
            stage="intake",
        )
        item = {"doc": d.name, "kind": d.kind, "words": d.words, "summary": r["summary"],
                "topics": r["topics"][:12]}
        if d.kind == "csv":
            item["columns"] = d.columns
            item["rows"] = len(d.rows)
        out.append(item)
    return out


def inventory_text(inv: list[dict]) -> str:
    lines = []
    for i in inv:
        extra = f" columns={i['columns']} rows={i['rows']}" if i["kind"] == "csv" else ""
        lines.append(f"- {i['doc']} ({i['kind']}{extra}): {i['summary']} Topics: {', '.join(i['topics'])}")
    return "\n".join(lines)


def clarify(llm: LLM, brief: str, inv: list[dict]) -> list[dict]:
    r = llm.ask(
        "You are a careful requirements interviewer.",
        render("clarify", brief=brief, inventory=inventory_text(inv), max_questions=MAX_QUESTIONS),
        schema=obj({"questions": A(obj({"question": S(300), "default": S(300)}), MAX_QUESTIONS)}),
        stage="intake",
    )
    qs = [q for q in r["questions"] if q.get("question", "").strip()]
    return qs[:MAX_QUESTIONS]  # hard cap, whatever the model returned


def interview(questions: list[dict], ask: AskFn | None) -> list[dict]:
    """ask=None means unattended: every default is taken and recorded as an assumption."""
    out = []
    for q in questions:
        if ask is None:
            out.append({**q, "answer": q["default"], "source": "default (unattended)"})
            continue
        a = ask(q["question"], q["default"]).strip()
        who = "requester (scripted answers file)" if getattr(ask, "scripted", False) else "requester"
        out.append({**q, "answer": a or q["default"], "source": who if a else "default (accepted)"})
    return out


def requirements(llm: LLM, brief: str, inv: list[dict], qa: list[dict]) -> dict:
    qa_text = "\n".join(f"Q: {x['question']}\nA: {x['answer']}" for x in qa) or "(none asked)"
    req = llm.ask(
        "You write precise requirements documents.",
        render("requirements", brief=brief, qa=qa_text, inventory=inventory_text(inv)),
        schema=obj({
            "agent_name": STR, "purpose": STR, "audience": STR, "tone": STR,
            "must_answer_topics": A(S(100), 12), "must_refuse_topics": A(S(100), 8), "answer_style": STR,
            "assumptions": A(S(250), 6),
        }),
        stage="intake",
        max_tokens=1500,
    )
    # Every subject the brief itself names must reach the groundability guard. Extracted from the
    # brief alone (no document inventory to bias it), merged first so no cap can drop them.
    asks = llm.ask("You extract requests from text precisely.", render("brief_asks", brief=brief),
                   schema=obj({"asks": A(S(100), 10)}), temperature=0.0, stage="intake")["asks"]
    merged: list[str] = []
    for t in [a for a in asks if a.strip()] + req["must_answer_topics"]:
        t = t.strip()
        if t and not any(token_coverage(t, m) >= 0.75 and token_coverage(m, t) >= 0.75 for m in merged):
            merged.append(t)
    req["brief_asks"] = asks
    req["must_answer_topics"] = merged[:14]
    req["must_refuse_topics"] = list(dict.fromkeys(t.strip() for t in req["must_refuse_topics"] if t.strip()))
    req["brief"] = brief
    req["clarifications"] = qa
    req["documents"] = inv
    return req


def requirements_md(req: dict) -> str:
    g = req.get("groundability", [])
    lines = [
        f"# Requirements: {req['agent_name']}",
        "",
        f"**Purpose:** {req['purpose']}",
        f"**Audience:** {req['audience']}",
        f"**Tone:** {req['tone']}",
        f"**Answer style:** {req['answer_style']}",
        "",
        "## Brief",
        "",
        f"> {req['brief'].strip()}",
        "",
        "## Clarifying questions",
        "",
    ]
    for x in req["clarifications"]:
        lines += [f"- **Q:** {x['question']}", f"  **A:** {x['answer']} _({x['source']})_"]
    lines += ["", "## Must answer (scope)", ""]
    for t in req["must_answer_topics"]:
        lines.append(f"- {t}")
    lines += ["", "## Must refuse", ""]
    for t in req["must_refuse_topics"]:
        lines.append(f"- {t}")
    if req.get("unsupported_topics"):
        lines += ["", "## GROUNDABILITY WARNING", "",
                  "The brief asks for these, but the documents cannot support them. The generated agent "
                  "will decline them and say the documents do not cover them, instead of guessing:", ""]
        for t in req["unsupported_topics"]:
            lines.append(f"- **{t}**")
    if g:
        lines += ["", "## Groundability check (per topic)", "",
                  "| Topic | Verdict | Evidence | Why |", "|---|---|---|---|"]
        for x in g:
            ev = f"{x['doc']}: \"{x['quote'][:90]}\"" if x.get("quote") else "-"
            lines.append(f"| {x['topic']} | {x['verdict']} | {ev.replace('|', '/')} | {x['reason'].replace('|', '/')} |")
    lines += ["", "## Assumptions", ""] + [f"- {a}" for a in req.get("assumptions", [])]
    lines += ["", "## Documents", ""]
    for d in req["documents"]:
        lines.append(f"- `{d['doc']}` ({d['kind']}, {d['words']} words): {d['summary']}")
    return "\n".join(lines) + "\n"


def dump(req: dict) -> str:
    return json.dumps(req, indent=2, ensure_ascii=False)
