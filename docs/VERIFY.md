# Verify

Offline submission audit from the repository root:

```powershell
python scripts/verify_submission.py
```

Prerequisites: Ollama running with `gemma3:4b` and `nomic-embed-text` pulled; `uv sync`.

```powershell
uv run pytest -q
```
Unit tests for the deterministic core (fact/quote/number matching, tool gate, calculator,
judge without an LLM, failure classifier, leak guard, prompt linter, CSV tool cases).
Expected: all pass, under 2 s, no Ollama needed.

```powershell
uv run forgeai build --brief demos/hr/brief.txt --docs demos/hr/docs --out runs/review-hr --unattended
```
Full factory run. Expected: `runs/review-hr/` holds requirements.{json,md}, tool_selection.json,
prompt_candidates.json, prompt_tournament.json, evalset.json (20+ cases), iterations/,
iteration_log.json, scorecard.json, judge_canaries.json, agent.json, report.md. The HR
requirements must flag salary credit date and income-tax topics as unsupported, and
tool_selection.json must attach no tools.

```powershell
uv run forgeai chat runs/hr/agent.json
```
Generic runner on any produced definition. Ask a policy question (expect an answer that cites a PDF)
and "when is my salary credited?" (expect a decline).

```powershell
uv run forgeai eval runs/procurement/agent.json --evalset runs/procurement/evalset.json
```
Re-scores a saved agent against a saved eval set.
