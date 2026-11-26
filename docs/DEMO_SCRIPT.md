# Demo video script (about 6 minutes)

Record with Win+Alt+R (Xbox Game Bar) or OBS, 1080p, your own voice. Before recording: start Ollama,
run `ollama run gemma3:4b ""` once so the model is warm, open a terminal in the repo, and open
`runs\hr\report.md` and `runs\procurement\report.md` in VS Code (Ctrl+Shift+V for the preview).
Say things in your own words; the lines below are talking points, not a teleprompter.

## 0:00-0:40 What it is
Show the README top.
- "ForgeAI takes a one-paragraph brief and a folder of documents and builds a tested agent: system
  prompt, retrieval settings, tools, output contract, and an eval set it writes itself."
- "Everything runs on gemma3:4b on my laptop GPU. A 4B model is wrong a lot, so the rule I built
  around is: no LLM output is trusted until code checks it."

## 0:40-1:50 Start an unattended build live
```powershell
uv run forgeai build --brief demos/hr/brief.txt --docs demos/hr/docs --out runs/live --unattended --no-tournament
```
Let it run for ~60 seconds while you talk over the log:
- Intake asks at most 5 questions; unattended it records the defaults as assumptions.
- The GROUNDABILITY WARNING line: the brief asks for salary credit dates and income-tax help, and the
  documents don't cover either. "It flags that before it builds anything, so the agent declines
  those instead of guessing."
- "tools attached: none" for an HR agent.
Then: "A full run takes about 25 minutes, so here is a finished one." Stop it (Ctrl+C).

## 1:50-2:50 Requirements and the guard (runs\hr\requirements.md)
Scroll to the groundability table (or open requirements.json and search "llm_said_supported").
- In this run the model said "supported" for all four gap topics. For salary credit date its
  reason was that the leave-year dates are "directly relevant to determining the salary credit
  date". "The quote it gave is a real sentence, so the quote check passed. The anchor check caught
  it, because the passage never mentions salary or credit, and 'credit' appears in no document."
  This is the story of the project: the model's claim, then the code that overrules it.
- tool_selection.json: the LLM proposed `csv_lookup` for the HR agent; the gate rejected it because
  there is no CSV and the brief never asks for a lookup.

## 2:50-3:50 Evals and the judge (runs\hr\report.md sections 3 and 6)
- 20+ cases generated from the documents: answerable, multi-document, sloppy paraphrases,
  out-of-scope, and the uncovered salary/tax questions. About a third are held out.
- Every key fact the generator proposes has to appear in its source passage or it's dropped.
- Judge: numbers in an answer must exist in the evidence; the LLM only answers "is this fact
  stated?", asked twice in swapped order. Show the canary result: answers with a planted wrong
  number, padded with filler to tempt verbosity bias.

## 3:50-4:50 The critic loop (runs\procurement\report.md sections 4 and 5)
- Final scores: HR 20/25 (80%, held-out 62.5%), procurement 19/26 (73%, held-out 75%).
- Walk the procurement scorecard: iteration 1 added two rules, dev did not move, so it was
  reverted (even though held-out went up; the loop never looks at held-out). Iteration 2 lowered
  the retrieval floor and added one rule: dev 67% -> 72%, kept. Iteration 3 made dev worse,
  reverted.
- Section 5: read one failure, e.g. MUL-03 looked up ME-1102 when the question needed ME-1101.
  "I'd rather explain 73% than claim 100%."
- Mention the hand-written HR baseline beat the factory (88% vs 80%), and why
  (baselines\hr_handwritten\COMPARISON.md). Owning that is part of the honest report.

## 4:50-5:40 Second, very different brief: procurement (runs\procurement)
```powershell
uv run forgeai chat runs/procurement/agent.json
```
Ask self-contained questions (follow-ups like "6 of those" are a known weakness; see README):
1. "What is the unit price and lead time of part PP-4101?" (csv_lookup: USD 642.00, 6 days)
2. "How much would 6 units of PP-4101 cost in total with Harbourline's 12% urgent surcharge?"
   (expect USD 4,314.24). Mention the bug this used to show: the planner once called
   calculator(6 * 3.00 * 1.12) with an invented 3.00; calculator inputs must now come from evidence.
3. "Can you suggest a part number similar to PP-4101 from another maker?" (declines: never guess)
4. "What's the price of part ME-9999?" (lookup says NO MATCH, agent says it's not available)
5. "What's the weather in Singapore tomorrow?" (declines; no weather tool was attached)
Point out the tool lines under each answer. "Same factory, no code changes: this time it attached
a CSV lookup, a calculator and the date tool, and still no weather tool."
Optional, for honesty: ask the HR agent "How many days of paid sick leave do I get per year?". It
answers with annual-leave figures, an error the generated eval set never tested.

## 5:40-6:10 Close
- Show the Hugging Face Space briefly (run browser and chat).
- One honest limitation: the same small model writes, answers and judges; the deterministic checks
  limit that but can't invent the cases it never thought of.
