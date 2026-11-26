# ForgeAI

ForgeAI takes a one-paragraph brief and a folder of documents and produces a working, tested
agent: system prompt, retrieval settings, tool selection, output contract, and an eval set it
wrote itself from the documents. It then runs a critic/optimizer loop (at most 3 iterations) and
hands back the agent plus a report that says what still fails and why.

Every stage runs on `gemma3:4b` through Ollama on a 6 GB laptop GPU. A 4B model gets things wrong
all the time, so the design rule is that no LLM output is trusted on its own: each claim that
matters is checked by code before the factory acts on it.

Built for the OceanAI Jr. GenAI Engineer assignment ("The Agent That Builds Agents").

## Demo video

A 5 min 27 s captioned walkthrough with synthesised narration: the HR brief going in, the guard
flagging what the documents can't support, live chat calls, and the recorded iteration scores.

https://github.com/user-attachments/assets/c864536f-dfff-4aae-aacb-bdf1c362872f

## Review the submission

- [Project website](https://jameskevinjones.github.io/forgeai/). Five times the code overruled the model, the seven stages, both runs and every eval case with the agent's real answer, all read from `runs/` at build time (source in `site/`).
- [Recorded walkthrough, 5 min 27 sec](demo/forgeai-walkthrough.mp4). A captioned terminal replay with synthesised narration, two fresh local chat calls and the recorded iteration scores. Download the MP4 if the repository viewer offers a raw-file link.
- [Evaluation report (PDF)](docs/evaluation.pdf). Results by split and iteration, all 51 final case decisions, limitations and reproduction instructions.
- Run `python scripts/verify_submission.py` from the repository root to reconcile the two final definitions, frozen questions, selected iterations and scores offline.
- [Post-review conversation checks](docs/review-smoke.json). The part lookup, weather refusal and quote clarification passed. The four-unit subtotal was correct at USD 1,552, but the agent skipped the calculator. These later checks are separate from the original benchmark.

## Results

Two unattended end-to-end runs on very different briefs, all artifacts committed in `runs/`:

| | HR policy assistant | Ship-spares procurement assistant |
|---|---|---|
| Documents | 3 policy PDFs | catalogue CSV (40 parts) + 3 PDFs |
| Intake | 5 questions, unattended (defaults recorded) | 5 questions, scripted requester answers |
| Groundability guard | flagged salary dates and income tax as unsupported (the LLM had said "supported" for all 4 gap topics; the anchor check overruled it) | no gaps (all 14 topics supported, 2 via the tool and umbrella rules) |
| Tools attached | none (LLM proposed `csv_lookup`; gate rejected it) | `csv_lookup`, `calculator`, `current_date` (no weather) |
| Eval cases | 25 (17 dev / 8 held-out) | 26 (18 dev / 8 held-out) |
| **Final pass rate** | **20/25 (80%)**: dev 88%, held-out 62.5% | **19/26 (73%)**: dev 72%, held-out 75% |
| Refusal accuracy | 100% | 86% |
| Grounded answers | 96% | 100% |
| Critic loop | 2 iterations, nothing kept (one rule rejected, one change reverted) | 3 iterations: 1 kept, 2 reverted |
| Judge canaries (16 known-truth answers) | full judge 100%, LLM alone 94% | full judge 100%, LLM alone 75%, 0 false accepts in both |
| Cost (RTX 4050 laptop) | 193 LLM calls, 234k tokens, 13 min | 604 calls, 1.0M tokens, 30 min |

Reports: [runs/hr/report.md](runs/hr/report.md), [runs/procurement/report.md](runs/procurement/report.md).

**What still fails.** In HR, 3 of 5 failures are half-refusals: the agent opens with "I cannot
answer this…" and then gives the right facts. The judge counts these as failures on purpose,
because a support agent that opens with "I can't" sends people away. The fourth cites invented
section numbers ("section 2.2"), which the number check caught. The fifth is a plain wrong refusal
of the whistleblowing question. In procurement the agent looked
up the wrong part twice (ME-1102 for ME-1101) and offered a fuel injector nozzle when asked for
"replacement seals". It also answered "delivery in 4 days" instead of calling the date tool, and
mixed up the two suppliers' urgent surcharges.

**Factory vs hand-written baseline.** I wrote the HR agent by hand
([baselines/hr_handwritten](baselines/hr_handwritten/COMPARISON.md)) and scored it on the
factory's own eval set: **22/25 (88%), held-out 87.5%**, ahead of the factory agent's 80%. The hand-written
prompt avoids the half-refusals and the invented section numbers, but I wrote it after seeing
those failure modes, so it is an optimistic baseline. The factory still wins on the salary
question: the hand-written agent leaked payroll-cycle details where it should have declined.

**Regression mode.** I changed the leave policy (24 → 26 days of annual leave) and re-ran the old
eval set. It flagged one case as a stale expectation rather than an agent regression. Of the rest,
19 cases still pass and 3 that used to fail now pass
([runs/hr_regression/regression.md](runs/hr_regression/regression.md)).

**Run-to-run variation.** Each run regenerates its eval set and prompts. During development an
HR run on slightly older code finished at 24/25 with held-out 88%; this one finished at 20/25.
With 8 held-out cases, one case moves that number by 12.5 points.

## How it works

```mermaid
flowchart LR
    B[Brief + docs] --> I[1. Intake interviewer<br/>max 5 questions]
    I --> G[2. Groundability guard]
    G -->|requirements.md<br/>human checkpoint| A[3. Agent generator<br/>3 prompt candidates]
    A --> E[4. Eval generator<br/>20+ cases, dev/holdout]
    E --> T[Prompt tournament<br/>on dev split]
    T --> J[5. Judge]
    J --> C[6. Critic: classify failures<br/>targeted fix, re-run, keep or revert]
    C -->|max 3 iterations| J
    C --> R[7. Report + agent.json]
    R --> CH[8. Generic chat runner]
```

| Requirement | Where | What keeps it honest |
|---|---|---|
| 1. Intake interviewer | `intake.py`, `prompts/clarify.md`, `prompts/requirements.md` | Hard cap of 5 questions in the schema and in code. Unattended mode records every default as an assumption. |
| 2. Groundability guard | `guard.py` | A topic counts as supported only if retrieval clears a floor, the LLM says yes, its "verbatim" quote is really in the passage, and the passage contains the topic's own key terms. The brief's asks are extracted from the brief alone, so the document inventory can't hide a gap. |
| 3. Agent generator | `generator.py`, `tools.py` | The LLM proposes tools; a deterministic gate over the brief decides. A linter patches in any missing grounding, citation or refusal clause and logs each patch. |
| 4. Eval generator | `evalgen.py`, `prompts/eval_*.md` | Key facts the LLM proposes are dropped unless they appear in their source passage. Multi-document cases merge two already-validated cases. CSV tool cases get their answers computed in Python. |
| 5. Judge | `judge.py`, `textutil.py` | Grounding (every number in the answer must appear in the evidence) and refusal are checked by code. The LLM only answers "is this fact stated?", asked twice with the order swapped. Judge canaries measure how often it can be fooled. |
| 6. Critic/optimizer | `optimizer.py` | Failures are classified as retrieval miss, prompt defect, hallucination or wrong refusal. Each category has an escalation ladder of small fixes. A change that lowers the dev score is reverted. A rule that would paste an eval answer into the prompt is rejected. |
| 7. Honest report | `report.py` | Dev and held-out scores are reported separately; the optimizer never sees held-out cases. |
| 8. Runnable product | `agent.py`, `forgeai chat`, `app.py` | The evals and the chat runner use the same runtime, so what was tested is what ships. |
| 9. Two demos | `runs/hr`, `runs/procurement` | Complete artifacts of both runs are committed. |

Stretch goals done: prompt tournament, token/time budget with early stopping, human checkpoint
on requirements, regression mode (`forgeai regress`), Streamlit UI (`app.py`) with a Hugging Face
Docker Space config in `deploy/hf-space/`.

## Run it

Needs [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/).

```powershell
ollama pull gemma3:4b
ollama pull nomic-embed-text
uv sync
```

Build an agent. At the review this runs unattended on an unseen brief and folder:

```powershell
uv run forgeai build --brief path\to\brief.txt --docs path\to\docs --out runs\review --unattended
```

Without `--unattended` it asks its clarifying questions in the terminal and shows the
requirements for approval before generating anything. `--answers file.json` answers from a file.
Documents can be PDF, Markdown, text or CSV. A run takes 25-45 minutes on an RTX 4050.

Chat with any produced agent:

```powershell
uv run forgeai chat runs\hr\agent.json
```

Web UI (run browser, chat, new builds):

```powershell
uv run --extra ui streamlit run app.py --server.address 127.0.0.1
```

The Streamlit read-only configuration shows the demo reports and evaluation results without a model server.
`deploy/hf-space/` holds a Docker Space that runs Ollama + gemma3:4b on CPU for live chat; Hugging
Face now requires a PRO plan for Docker Spaces, so it is not deployed.

Other commands: `forgeai eval <agent.json> --evalset <evalset.json>` re-scores a saved agent, and
`forgeai regress --run runs\hr --docs <changed docs> --out runs\hr-v2` rebuilds the agent from the
same requirements, re-runs the old eval set, and separates real regressions from expectations the
new documents made stale.

Unit tests (no model needed): `uv run pytest -q`.

## What a run writes

| File | Contents |
|---|---|
| `requirements.md` / `.json` | Scope, audience, tone, must-answer and must-refuse topics, Q&A, assumptions, per-topic groundability verdicts |
| `tool_selection.json` | What the LLM proposed, what the gate decided, and the evidence |
| `prompt_candidates.json`, `prompt_tournament.json` | Three system prompts and their dev scores |
| `evalset.json` | The generated cases with expected sources and key facts, plus generator self-check stats |
| `iterations/iterN_agent.json`, `iterN_results.json` | Every intermediate agent and its per-case results |
| `iteration_log.json`, `scorecard.json` | What changed, why, which failures it targeted, score before and after |
| `judge_canaries.json` | Judge accuracy on answers with known truth |
| `agent.json` | The final agent definition, loadable by `forgeai chat` |
| `report.md` | The human-readable report |

## Demo data

Both corpora are synthetic and were written by an LLM from `demos/SYNTHESIS_PROMPT.md`; sources
are in `demos/_synthesis/` and `demos/make_docs.py` renders them to PDF. The HR brief deliberately
asks for salary credit dates and income-tax help, which the documents do not cover, to test the
groundability guard.

## What running it caught

Every check in the table above exists because a real run failed without it:

- **The guard missed the brief's gaps.** The requirements step split "leave" into 12 subtopics and
  never listed salary dates or income tax, so the guard never checked them. The brief's asks are
  now extracted from the brief alone and checked first.
- **The guard believed a real but irrelevant quote.** For "salary credit date" the model answered
  "supported" and quoted *"The leave year runs from 1 April to 31 March"*. The quote really is in
  the document, so the verbatim check passed. The anchor check (the passage must mention the
  topic's own key terms) now rejects it.
- **The generated prompt planted a hallucination.** One system prompt gave the example citation
  *"According to Policy Document 12.3, Section 4"*, and the agent then cited "Policy 12.3" in real
  answers. The judge's number check caught it in the eval; the linter now strips sentences with
  numbers that occur in no document, and the optimizer diagnoses a planted number as a prompt
  defect and removes it.
- **The judge was fooled by its own canary.** An answer saying "up to 11 days ... the 5-day limit"
  passed the fact "5 days of unused leave" because the 5 appeared elsewhere. Numbers must now share
  a sentence with the word that follows them in the fact.
- **The guard was too strict for computed answers.** On the procurement brief it flagged "total
  order cost", "stock" and "expected delivery dates" as gaps, because no sentence states them; the
  CSV and the calculator and date tools produce them. Tools are now chosen before the guard, and a
  topic an attached tool serves (with its inputs present in the documents) counts as supported.
- **The critic wrote a fix that pointed the wrong way.** To fix over-refusal it proposed "if the
  answer is not explicitly stated, decline the question". The keep-or-revert check caught it
  (dev fell, so it was reverted), and rules that tell the agent to decline are now rejected for
  that failure category before they are even tried.
- **Multi-document eval cases had real but irrelevant expected facts.** They are now built by
  merging two cases that were already validated on their own.
- **A calculator call laundered a hallucination.** Asked for "6 units of PP-4101 with the 12%
  surcharge", the planner called `calculator(6 * 3.00 * 1.12)`; 3.00 appears nowhere, and because the
  result came from a tool, the number check would have accepted the answer "USD 20.16". The runtime now
  rejects a calculator call whose numbers are not in the question, excerpts or earlier tool results,
  and the CSV lookup returns only the best-matching rows. Found by hand-testing, not by the eval set.
- **Ollama auto-updated itself mid-run** and four cases were scored as agent failures. Calls now
  retry with backoff, and cases that still hit a server error are excluded from scores and listed.

## Known limitations

- One model writes the eval set, runs the agent and judges it. The deterministic checks limit how
  far the model can grade its own homework, but they can't add cases the generator never
  imagined. `--judge-model` lets you judge with a different model family.
- The held-out split is small (about 8 cases), so one case moves it by more than 10 points.
- "Grounded" is checked on numbers and citations. A wrong claim that contains no number can pass.
- Retrieval scores alone can't separate off-topic questions from on-topic ones (measured 0.46 vs
  0.5), so refusals depend on the prompt and are checked by the judge.
- The measured HR run rejected a useful rule containing "before considering refusal". After evaluation,
  a targeted fix allowed this phrase and negated decline instructions while still checking the rest of
  the rule. A regression test replays the recorded proposal. Its effect on a new agent's pass rate is unmeasured.
- Hand-testing found errors the generated eval sets missed: the HR agent answered "how many days
  of sick leave" with the annual-leave figures, and the procurement agent named the technical
  manager instead of the technical director for a USD 30,000 order. Follow-up questions ("6 of
  those", "when will it arrive") are weak: history only reaches retrieval and the prompt, and the
  date tool is often not called.
- The judge is strict by design. It rejected "Delivery terms are EXW Hamburg" for the fact
  "Prices are ex works (EXW) Hamburg". Strict matching keeps false accepts at zero in the canaries,
  at the cost of some false rejects.
