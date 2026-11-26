# Decisions

## 2026-11-26: Preserve the measured runs during independent review

The local submission review retains the factory-generated run artefacts from commit `506106d`. An offline script reconciles the per-case evidence. New conversation checks and their tool traces have a separate file. Refusing to reuse a non-empty output directory prevents a later build from mixing new evidence with old scores.

## 2026-11-26: One small local model for every stage (gemma3:4b via Ollama)
The assignment says every stage runs on a small, imperfect open model. gemma3:4b fits the
6 GB RTX 4050 at 100% GPU (~50 tok/s warm) and supports Ollama's JSON-schema mode, which
every stage uses for structured output. `--judge-model` / `FORGEAI_MODEL` let you swap models.
Rejected: a hosted API (breaks the brief), a 7-8B model (would spill to CPU on 6 GB).

## 2026-11-26: Deterministic checks gate every LLM claim
The guard accepts a topic only if the LLM's verbatim quote is really in the passage; eval key
facts are dropped unless they appear in their source passage; the judge decides grounding and
refusal deterministically and uses the LLM only for single-fact paraphrase checks (asked in
both orders); tools are attached only if a keyword gate over the brief agrees with the LLM.
Why: the brief rewards a pipeline that "distrusts itself". Cost: the deterministic fact
matcher is conservative, so synonym paraphrases need the LLM fallback.

## 2026-11-26: Dev/holdout split; optimizer only sees dev
With ~25 generated cases and fixes derived from failures, tuning on the full set would
overfit and inflate the score. ~1/3 of each category is held out and reported separately.
An LLM-written rule that contains an eval answer (number or phrase) is rejected (`_leaks`).

## 2026-11-26: Targeted fixes via per-category escalation ladders
retrieval_miss -> top_k, min_score, chunk size, lexical weight; wrong_refusal / hallucination /
prompt_defect -> one LLM-written general rule appended to `rules` (never a full prompt
rewrite), plus score-floor moves. Max 2 fixes per iteration, each logged with the failures it
targets; a change that lowers the dev score is reverted.

## 2026-11-26: Hybrid retrieval with absolute (not min-max) score scaling
Min-max normalisation would give the best chunk 1.0 for any query, making `min_score` useless
as an out-of-scope signal. Measured: on-topic queries score 0.5-0.8, off-topic 0.45-0.47, so
the floor alone cannot separate them; refusal is the prompt's job and the judge's to check.

## 2026-11-26: Tool gate reads the brief + requester answers only
LLM-written requirement text could otherwise talk the factory into a tool ("calculate leave
balance" -> calculator on an HR agent). The gate's evidence string is logged per tool.

## 2026-11-26: Model-server failures are retried, then excluded from scores
Ollama's auto-updater shut the server down mid-run (17:02, 0.40.16 -> 0.40.18); four eval cases
were scored as agent failures and an earlier embed call hung past 300 s. Now every Ollama call
retries with backoff, a failed case is retried once more after 20 s, and a case that still errors
is marked `infra_error`, excluded from every pass rate and listed in the report.

## 2026-11-26: Judge matching is sentence-bound
A judge canary ("11 days of unused leave ... the 5-day limit") fooled the bag-of-words fact
matcher, because the right number appeared elsewhere in the answer. A fact's numbers must now share a
sentence with the word that follows them in the fact. Values derived from a user-given number
and an evidence number by one arithmetic step (9 months x 2 days = 18) are not hallucinations.
Refusal phrasing counts only in the opening sentence.

## 2026-11-26: Prompt linter strips numbers that exist in no document
A generated prompt contained 'For example: According to Policy Document 12.3, Section 4' and
the agent copied the invented reference into answers. The linter now drops such sentences; the
optimizer also diagnoses a planted number as a prompt_defect and removes it (off-ladder fix).

## 2026-11-26: Keep an optimizer change only if dev strictly improves
Earlier rule kept ties. In a procurement run, iteration 1 added two prompt rules, dev stayed at
56%, and held-out fell from 75% to 62.5%. A change with no measured dev gain is extra prompt
text with no evidence behind it, so ties now revert. Honest note: this rule change was prompted
by seeing that run's held-out number; the rule itself only ever looks at dev.

## 2026-11-26: Guard rescues computed/tabular topics and umbrella topics
"total order cost", "stock", "expected delivery dates" were flagged as gaps because no sentence
states them, though the CSV and the attached tools serve them. Tools are now selected before the
guard, and an LLM 'no' is overridden only via (A) an attached tool's intent + corpus terms, or
(B) the topic's key terms coming from already-verified topics. Real gaps (salary, income tax in
HR) cannot pass either path; unit tests pin that.

## 2026-11-26: Critic rules get a direction check
gemma wrote "If the answer is not explicitly stated, decline the question" as a fix for wrong
refusals. Rules fixing over-refusal that tell the agent to decline are rejected and regenerated.

## 2026-11-26: Demo corpora are synthetic, written by Claude Opus 5.5
Allowed by the assignment. Sources in `demos/_synthesis/`, prompt in
`demos/SYNTHESIS_PROMPT.md`. The HR brief deliberately asks for salary credit dates and
income-tax help, which the documents do not cover, to exercise the groundability guard.
