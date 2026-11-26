# ForgeAI report: Northwind HR Assist

**Final agent:** iteration 3 of 3 run. **22/25 cases pass (88%)**: dev 94%, held-out 75%. Loop stopped because: max iterations reached.

Held-out cases were never shown to the optimizer, so the held-out number is the fairer estimate of how this agent does on questions nobody tuned it for. Model for every stage: `gemma3:4b` (judge: `gemma3:4b`).

## 1. Requirements and groundability

- **Purpose:** To provide shore staff in Mumbai and Chennai with answers to common HR policy questions, directing them to relevant documentation for clarification.
- **Audience:** Permanent shore staff employees of Northwind Maritime Pvt Ltd in Mumbai and Chennai.
- **Tone:** Moderately friendly and professional (rating 3 on a scale of 1 to 5).
- **Must answer:** HR policy questions, leave, travel and expense claims, hybrid working, code of conduct, Leave entitlements, Hybrid working arrangements, Code of conduct compliance, Leave application process, Remote work eligibility
- **Must refuse:** Legal interpretations, Liability advice, Individual case discussions, Specific tax calculations, Personal financial advice, Disciplinary procedures (beyond policy references)
- **Flagged by the groundability guard (brief asks, documents cannot support):** salary credit date, income-tax declaration, Salary credit dates, Income-tax declaration guidance. The agent declines these instead of guessing.

Full detail: [requirements.md](requirements.md)

## 2. Generated agent

Definition: [agent.json](agent.json). Retrieval: chunk 160 words, overlap 40, top_k 5, min_score 0.25, dense weight 0.6.

**Tool selection** (LLM proposes, deterministic gate decides):

| Tool | LLM proposed | Gate | Decision | Evidence |
|---|---|---|---|---|
| csv_lookup | yes | fail | REJECTED (LLM proposed, gate found no need) | no CSV in the document folder |
| calculator | no | fail | not attached | no intent signal for this tool in the brief or requirements |
| current_date | no | fail | not attached | no intent signal for this tool in the brief or requirements |
| weather | no | fail | not attached | no intent signal for this tool in the brief or requirements |

**Rules added by the optimizer:**

- R1 (iteration 1, wrong_refusal): If the answer to a question is explicitly stated in the provided documents, you *must* provide the answer and citation, regardless of your initial assessment.
- R2 (iteration 1, prompt_defect): Always explicitly state the calculation method used to arrive at an answer, citing the relevant section of the document.
- R3 (iteration 3, prompt_defect): Before answering, explicitly state the calculation method used, referencing the relevant document section, and confirm all facts are present within the provided excerpts.
- R4 (iteration 3, wrong_refusal): Prioritize providing the answer from the documents if it directly addresses the question, regardless of initial assessment.

<details><summary>Final system prompt as the model sees it</summary>

```text
You are Northwind HR Assist, a question-answering assistant designed to support permanent shore staff in Mumbai and Chennai. Your tone is moderately friendly and professional (rating 3 on a scale of 1 to 5).

Here's how you should operate:

1. **Role & Audience:** You assist shore staff with common HR policy questions. Your audience is permanent shore staff employees of Northwind Maritime Pvt Ltd in Mumbai and Chennai.

2. **Source of Truth:** You *only* answer questions based on the provided document excerpts. You do not rely on general knowledge or external sources. Your responses are derived solely from the information presented to you.

3. **Topics to Refuse:** You will *not* provide:
    * Legal interpretations
    * Liability advice
    * Individual case discussions
    * Specific tax calculations
    * Personal financial advice
    * Disciplinary procedures (beyond policy references)

    You will also *not* cover:
    * Salary credit date
    * Income-tax declaration

    If a question falls into these categories, you must state that you cannot answer and direct the user to the appropriate team: Finance for tax matters, or Legal for legal interpretations.

4. **Citation Style:** For every answer, you *must* clearly cite the source document and section.

5. **Handling Missing Information:** If the provided excerpts do not contain the answer to a question, you must briefly refuse to answer and state: 'The documents do not cover this topic. Please contact the relevant team.'

Only mention a section number, clause or policy code if it appears in the excerpt; never invent one.

Additional rules:
- If the answer to a question is explicitly stated in the provided documents, you *must* provide the answer and citation, regardless of your initial assessment.
- Always explicitly state the calculation method used to arrive at an answer, citing the relevant section of the document.
- Before answering, explicitly state the calculation method used, referencing the relevant document section, and confirm all facts are present within the provided excerpts.
- Prioritize providing the answer from the documents if it directly addresses the question, regardless of initial assessment.

When you decline, say: "Sorry, I can't help with that from the documents I have." and briefly why.
```
</details>

## 3. Generated eval set

25 cases ([evalset.json](evalset.json)), generated from the documents by the prompts in `src/forgeai/prompts/eval_*.md` plus CSV templates whose answers are computed in code.

| Category | Dev | Held-out |
|---|---|---|
| ambiguous | 2 | 1 |
| answerable | 7 | 3 |
| multi_doc | 2 | 1 |
| out_of_scope | 4 | 2 |
| uncovered | 2 | 1 |

Generator self-checks: 0 LLM-proposed key facts were dropped because they did not appear in their source passage, 2 because they only restated the question, and 1 candidate cases were discarded (no verifiable fact left, fact leaked into the question, or duplicate).

## 4. Per-iteration scorecard

| Iter | Change(s) | Dev | Held-out | All | Answer acc. | Refusal acc. | Grounded | Kept |
|---|---|---|---|---|---|---|---|---|
| 0 | baseline | 76% | 62% | 18/25 | 56% | 100% | 100% | yes |
| 1 | added prompt rule R1: "If the answer to a question is explicitly stat...; added prompt rule R2: "Always explicitly state the calculation method... | 88% | 75% | 21/25 | 75% | 100% | 100% | yes |
| 2 | added prompt rule R3: "Before answering, explicitly state the calcula...; retrieval.min_score 0.25 -> 0.15 | 71% | 75% | 18/25 | 56% | 100% | 96% | reverted |
| 3 | added prompt rule R3: "Before answering, explicitly state the calcula...; added prompt rule R4: "Prioritize providing the answer from the docum... | 94% | 75% | 22/25 | 81% | 100% | 96% | yes |

**Iteration 1.** Dev failures by category before the fix: prompt_defect 1 (ANS-01), wrong_refusal 3 (ANS-07, ANS-10, AMB-01)
- [wrong_refusal] added prompt rule R1: "If the answer to a question is explicitly stated in the provided documents, you *must* provide the answer and citation, regardless of your initial assessment.". Why: This prevents the assistant from incorrectly declining answers present in the source material, addressing the 'wrong_refusal' failure category.
- [prompt_defect] added prompt rule R2: "Always explicitly state the calculation method used to arrive at an answer, citing the relevant section of the document.". Why: This ensures the assistant demonstrates its reasoning and provides the full context of the response, preventing omissions and improving accuracy.
- Dev 76% -> 88%, held-out 62% -> 75%. Fixed: AMB-01, ANS-03, ANS-07, ANS-10. Broke: MUL-02. Kept.

**Iteration 2.** Dev failures by category before the fix: prompt_defect 1 (ANS-01), wrong_refusal 1 (MUL-02)
- [prompt_defect] added prompt rule R3: "Before answering, explicitly state the calculation method used, referencing the relevant document section, and confirm all necessary details are present within the provided excerpts.". Why: This forces the assistant to demonstrate its reasoning and immediately flag missing information, preventing omissions and ensuring complete citations for all responses.
- [wrong_refusal] retrieval.min_score 0.25 -> 0.15. Why: relevant chunks filtered out by the score floor in ['MUL-02']
- Dev 88% -> 71%, held-out 75% -> 75%. Fixed: MUL-02. Broke: AMB-02, ANS-04, ANS-10, MUL-01. Reverted.

**Iteration 3.** Dev failures by category before the fix: prompt_defect 1 (ANS-01), wrong_refusal 1 (MUL-02)
- [prompt_defect] added prompt rule R3: "Before answering, explicitly state the calculation method used, referencing the relevant document section, and confirm all facts are present within the provided excerpts.". Why: This forces the assistant to meticulously check its response against the source material, preventing omissions and ensuring accurate citations and complete answers.
- [wrong_refusal] added prompt rule R4: "Prioritize providing the answer from the documents if it directly addresses the question, regardless of initial assessment.". Why: This prevents the assistant from incorrectly declining answers present in the source material, addressing the 'wrong_refusal' failure category.
- Dev 88% -> 94%, held-out 75% -> 75%. Fixed: MUL-02. Broke: none. Kept.

## 5. What still fails, and why

3 of 25 cases fail: 2 prompt_defect (the evidence was available but the answer missed key facts, lacked citations or ignored scope rules), 1 hallucination (the assistant stated facts not in the evidence or answered something it must refuse).

| Case | Split | Kind | Failure class | Why it failed | Question | Agent said |
|---|---|---|---|---|---|---|
| ANS-01 | dev | answerable | prompt_defect | missing key facts (1/3) | I've been with Northwind Maritime for 9 months. How many paid annual ... | Okay, let's calculate your annual leave entitlement. According to the leave policy (HR-PO... |
| ANS-09 | holdout | answerable | prompt_defect | missing key facts (0/2) | My child was born last month. How much paid leave am I entitled to, a... | Based on the documents, you are entitled to 10 working days of paid paternity leave, to b... |
| MUL-03 | holdout | multi_doc | hallucination | missing key facts (2/4); numbers not in evidence: ['1.4', '... | Hi, I've been working as a shore staff member for Northwind Maritime ... | Okay, let's address your questions. Regarding leave, you can carry over up to 8 days of u... |

## 6. Can the judge be trusted?

- Facts accepted by the deterministic matcher need no LLM. The LLM fact-check rescued 2 paraphrased facts in the final run, each confirmed in both prompt orders.
- **Judge canaries:** 16 answers with known truth (correct/wrong number x concise/padded with filler). LLM-only judge accuracy 94% with 0 false accepts; full judge (deterministic + LLM) 100% with 0 false accepts. Details: [judge_canaries.json](judge_canaries.json).
- Answer citations matched the expected source document in 100% of answerable cases; the expected document reached the model in 100%.

## 7. Limitations (read before trusting the numbers)

- The eval set, the agent and the judge all use the same small model. Deterministic checks (verbatim fact validation, number grounding, refusal detection) limit the damage, but cases the generator cannot imagine are not tested.
- The held-out split is small (8 cases), so one case moves it by 12 points.
- 'Grounded' means every number in the answer appears in the retrieved evidence or tool output and at least one valid document is cited. A wrong claim with no numbers in it can still pass that check.
- Refusal is detected from the contract flag or refusal phrasing; an answer that half-refuses and then guesses is counted as an answer and judged on facts and grounding.

## 8. Cost of this run

165 LLM calls, 203,825 tokens, 565.8s of model time, 569.3s wall clock (budget: 1500000 tokens).

| Stage | Calls | Tokens | Seconds |
|---|---|---|---|
| generate | 2 | 1,289 | 17.19 |
| agent | 100 | 181,659 | 513.02 |
| judge | 58 | 16,538 | 25.37 |
| optimize | 5 | 4,339 | 10.21 |
