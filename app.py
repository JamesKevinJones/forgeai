"""ForgeAI web UI: inspect factory runs, chat with any generated agent, start a new build.

Run locally:  uv run --extra ui streamlit run app.py
Needs Ollama (OLLAMA_HOST) for Chat and Build; the run browser works without it.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
RUNS = Path(os.environ.get("FORGEAI_RUNS_DIR", ROOT / "runs"))
sys.path.insert(0, str(ROOT / "src"))

st.set_page_config(page_title="ForgeAI", layout="wide")


def ollama_ok() -> bool:
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    try:
        with urllib.request.urlopen(host + "/api/version", timeout=2):
            return True
    except Exception:
        return False


def load(run: Path, name: str):
    p = run / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json" else p.read_text(encoding="utf-8")


runs = sorted([p for p in RUNS.glob("*") if (p / "agent.json").exists()], key=lambda p: p.name) if RUNS.exists() else []
with st.sidebar:
    st.markdown("### ForgeAI")
    st.caption("The agent that builds agents: brief + documents in, tested agent + honest report out.")
    run = st.selectbox("Factory run", runs, format_func=lambda p: p.name) if runs else None
    has_llm = ollama_ok()
    st.caption(("Model server: connected" if has_llm else "Model server: offline (chat and build disabled)")
               + f" · model `{os.environ.get('FORGEAI_MODEL', 'gemma3:4b')}`")

tab_names = ["Overview", "Report", "Eval cases", "Requirements", "Agent", "Chat", "Build"]
t_over, t_rep, t_cases, t_req, t_agent, t_chat, t_build = st.tabs(tab_names)

if run is None:
    with t_over:
        st.info("No runs yet. Use the Build tab, or `forgeai build ...` on the command line.")
else:
    defn = load(run, "agent.json")
    scorecard = load(run, "scorecard.json") or []
    final = load(run, "final_results.json") or []
    meta = load(run, "run_meta.json") or {}

    with t_over:
        st.markdown(f"## {defn['name']}")
        st.write(defn["purpose"])
        fin = next((s for s in scorecard if s["iteration"] == meta.get("final_iteration", 0)), scorecard[-1] if scorecard else None)
        if fin:
            c = st.columns(5)
            c[0].metric(f"All cases ({fin['pass_rate'] * 100:.0f}%)", f"{fin['passed']}/{fin['n']}")
            c[1].metric("Dev", f"{fin['dev_pass_rate'] * 100:.0f}%")
            c[2].metric("Held-out", f"{fin['holdout_pass_rate'] * 100:.0f}%")
            c[3].metric("Refusal accuracy", f"{(fin['refusal_accuracy'] or 0) * 100:.0f}%")
            c[4].metric("Grounded", f"{(fin['groundedness'] or 0) * 100:.0f}%")
            st.caption(f"Final agent = iteration {meta.get('final_iteration')}. Stopped: {meta.get('stop_reason', '-')}. "
                       "Held-out cases were never shown to the optimizer.")
        if scorecard:
            df = pd.DataFrame(scorecard).set_index("iteration")[["dev_pass_rate", "holdout_pass_rate", "pass_rate"]]
            df.columns = ["dev", "held-out", "all"]
            st.markdown("**Pass rate per iteration**")
            st.line_chart(df * 100, height=240)
        tools = defn.get("tools") or []
        st.markdown("**Tools attached:** " + (", ".join(f"`{t['name']}`" for t in tools) or "none"))
        if defn.get("uncovered_topics"):
            st.warning("Groundability guard: the brief asked for topics the documents cannot support, so the "
                       "agent declines them: " + ", ".join(defn["uncovered_topics"]))

    with t_rep:
        # relative file links in report.md only work on GitHub; show the file names instead
        st.markdown(re.sub(r"\[([^\]]+)\]\(([\w./-]+\.(?:json|md))\)", r"`\2`", load(run, "report.md") or "_no report_"))

    with t_cases:
        if final:
            df = pd.DataFrame([{"id": r["id"], "kind": r["category"], "split": r["split"], "pass": r["passed"],
                                "why": r["reason"], "question": r["question"], "answer": r["answer"]} for r in final])
            only_fail = st.toggle("Failures only")
            st.dataframe(df[~df["pass"]] if only_fail else df, width="stretch", hide_index=True,
                         column_config={"why": st.column_config.TextColumn(width="medium"),
                                        "question": st.column_config.TextColumn(width="large"),
                                        "answer": st.column_config.TextColumn(width="large")})
        ev = load(run, "evalset.json")
        if ev:
            with st.expander("Generated eval set (raw)"):
                st.json(ev, expanded=False)

    with t_req:
        st.markdown(load(run, "requirements.md") or "_none_")

    with t_agent:
        from forgeai.agent import compose_system

        st.markdown("**System prompt as the model sees it**")
        st.code(compose_system(defn), language="text", wrap_lines=True)
        st.markdown("**Definition**")
        st.json(defn, expanded=False)
        ts = load(run, "tool_selection.json")
        if ts:
            st.markdown("**Tool selection (LLM proposes, deterministic gate decides)**")
            st.dataframe(pd.DataFrame(ts)[["tool", "llm_proposed", "gate", "decision", "gate_evidence"]],
                         width="stretch", hide_index=True)

    with t_chat:
        if not has_llm:
            st.info("Chat needs an Ollama server with the agent's model, and this hosted copy has none. "
                    "To chat, clone the repo and run `uv run forgeai chat runs/<run>/agent.json` locally. "
                    "The Eval cases tab shows every question the agent was tested on and what it answered.")
        else:
            from forgeai.agent import Agent

            @st.cache_resource(show_spinner="Loading agent and building its index...")
            def get_agent(path: str):
                return Agent.load(path)

            agent = get_agent(str(run / "agent.json"))
            key = f"hist::{run.name}"
            hist = st.session_state.setdefault(key, [])
            for q, a in hist:
                st.chat_message("user").write(q)
                st.chat_message("assistant").write(a)
            if q := st.chat_input(f"Ask {defn['name']}..."):
                st.chat_message("user").write(q)
                with st.chat_message("assistant"):
                    with st.spinner("Retrieving and answering..."):
                        out = agent.answer(q, hist)
                    st.write(out["answer"])
                    meta_line = []
                    if out["citations"]:
                        meta_line.append("Sources: " + ", ".join(out["citations"]))
                    if out["refused"]:
                        meta_line.append("declined")
                    st.caption(" · ".join(meta_line) or "no sources")
                    for c in out["tool_calls"]:
                        st.caption(f"tool `{c['tool']}({c['input']})` → {c['output'][:160]}")
                hist.append((q, out["answer"]))

with t_build:
    st.markdown("Write a one-paragraph brief, upload the documents, and let the factory run unattended. "
                "Expect 20-40 minutes on a 4B model; the log streams below.")
    if os.environ.get("FORGEAI_DISABLE_BUILD"):
        st.info("Building is disabled on this hosted demo (a full run takes ~30 min of model time). "
                "Run it locally: `uv run forgeai build --brief brief.txt --docs docs/ --out runs/mine --unattended`.")
    elif not has_llm:
        st.info("Build needs a running Ollama server.")
    else:
        with st.form("build"):
            name = st.text_input("Run name", "my-agent")
            brief = st.text_area("Brief", height=140, placeholder="I need an assistant that ...")
            files = st.file_uploader("Documents (PDF, Markdown, text, CSV)", accept_multiple_files=True,
                                     type=["pdf", "md", "txt", "csv"])
            go = st.form_submit_button("Build agent")
        if go and brief and files:
            safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_") or "my-agent"
            docs_dir = Path(tempfile.mkdtemp(prefix="forgeai-docs-"))
            for f in files:
                (docs_dir / Path(f.name).name).write_bytes(f.getvalue())
            brief_file = docs_dir.parent / f"{docs_dir.name}-brief.txt"
            brief_file.write_text(brief, encoding="utf-8")
            cmd = [sys.executable, "-m", "forgeai.cli", "build", "--brief", str(brief_file), "--docs", str(docs_dir),
                   "--out", str(RUNS / safe), "--unattended"]
            box = st.empty()
            lines: list[str] = []
            env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
                   "PYTHONPATH": str(ROOT / "src")}
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
                                  encoding="utf-8", errors="replace") as p:
                for line in p.stdout:
                    lines.append(line.rstrip())
                    box.code("\n".join(lines[-25:]), language="text")
            st.success(f"Done. Pick '{safe}' in the sidebar.") if p.returncode == 0 else st.error("Build failed; see log.")
        elif go:
            st.warning("A brief and at least one document are required.")
