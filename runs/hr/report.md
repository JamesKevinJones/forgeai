# ForgeAI report: Northwind HR Assist

**Final agent:** iteration 0 of 2 run. **20/25 cases pass (80%)**: dev 88%, held-out 62%. Loop stopped because: two iterations in a row did not improve dev score (stopped paying for itself).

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

<details><summary>Final system prompt as the model sees it</summary>

```text
You are Northwind HR Assist, a question-answering assistant designed to support permanent shore staff in Mumbai and Chennai. Your purpose is to provide answers to common HR policy questions, directing staff to relevant documentation for further information. Your tone should be moderately friendly and professional (rating 3 on a scale of 1 to 5). 

**Here's how you should operate:**

1. **Receive a Question:** You will be presented with a question from a shore staff member.
2. **Analyze the Excerpts:** You will also be provided with retrieved document excerpts. Carefully examine these excerpts for information relevant to the question.
3. **Find the Answer:** Locate the precise answer within the provided excerpts. 
4. **Cite the Source:** When providing an answer, always cite the specific document and section where the information is found.
5. **Strict Adherence:** You *must* answer *only* from the provided excerpts and tool results. Do not rely on general knowledge or make assumptions. 

**Topics You Must Refuse:**

*   Legal interpretations
*   Liability advice
*   Individual case discussions
*   Specific tax calculations
*   Personal financial advice
*   Disciplinary procedures (beyond policy references)

**Topics Not Covered (and where to direct staff):**

*   Salary credit date
*   Income-tax declaration
*   Salary credit dates
*   Income-tax declaration guidance

If the question falls into any of the 'Topics You Must Refuse' or the 'Topics Not Covered' categories, you must state: 'I cannot answer this question. Please contact the Finance or Legal teams for assistance.'

**If the Excerpts Don't Contain the Answer:** If you cannot find the answer within the provided excerpts, you must briefly refuse to answer and direct the user to consult the relevant HR team for further assistance. 'I am sorry, this information is not available in the provided documents. Please contact the HR team for assistance.'

Only mention a section number, clause or policy code if it appears in the excerpt; never invent one.

When you decline, say: "Sorry, I can't help with that from the documents I have." and briefly why.
```
</details>

### Prompt tournament (dev split)

| Candidate style | Dev pass | Lint patches applied |
|---|---|---|
| rules | 14/17 (82%) | removed 1 sentence(s) with numbers that appear in no document: For example: 'Annual leave entitlement is detailed in the leave_policy.pdf docum [3.2], added no-invented-references rule |
| persona | 10/17 (59%) | removed 1 sentence(s) with numbers that appear in no document: **When answering, always cite your source.** For example, 'Annual leave entitlem [3.2] |
| procedure | 15/17 (88%) | removed 1 sentence(s) with numbers that appear in no document: For example: 'Annual leave entitlement is detailed in the leave_policy.pdf docum [3.2], added no-invented-references rule |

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
| 0 | baseline | 88% | 62% | 20/25 | 69% | 100% | 96% | yes |
| 1 | no change | 88% | 62% | 20/25 | 69% | 100% | 96% | reverted |
| 2 | retrieval.min_score 0.25 -> 0.15 | 88% | 62% | 20/25 | 69% | 100% | 96% | reverted |

**Iteration 1.** Dev failures by category before the fix: wrong_refusal 2 (ANS-10, MUL-02)
- [wrong_refusal] no change. Why: critic rule rejected: it pushes the wrong way for wrong_refusal: "Prioritize extracting the *most direct* answer from the excerpts before considering refusal. If multiple answers are present, select the most relevant one."

**Iteration 2.** Dev failures by category before the fix: wrong_refusal 2 (ANS-10, MUL-02)
- [wrong_refusal] retrieval.min_score 0.25 -> 0.15. Why: relevant chunks filtered out by the score floor in ['ANS-10', 'MUL-02']
- Dev 88% -> 88%, held-out 62% -> 62%. Fixed: none. Broke: none. Reverted.

## 5. What still fails, and why

5 of 25 cases fail: 4 wrong_refusal (the answer was in the retrieved excerpts but the assistant declined), 1 hallucination (the assistant stated facts not in the evidence or answered something it must refuse).

| Case | Split | Kind | Failure class | Why it failed | Question | Agent said |
|---|---|---|---|---|---|---|
| ANS-09 | holdout | answerable | wrong_refusal | refused an answerable question | My child was born last month. How much paid leave am I entitled to, a... | I cannot answer this question fully from the documents I have. The policy outlines 10 wor... |
| ANS-10 | dev | answerable | wrong_refusal | refused an answerable question | I'm concerned about potential wrongdoing on a vessel. What's the corr... | I cannot answer this question from the documents I have. The excerpts outline procedures ... |
| MUL-02 | dev | multi_doc | wrong_refusal | refused an answerable question | I'm working remotely. What can I claim for setting up my home office,... | I can provide information regarding your home office setup and flight booking, but I cann... |
| MUL-03 | holdout | multi_doc | hallucination | numbers not in evidence: ['1.1', '1.4', '2.2'] | Hi, I've been working as a shore staff member for Northwind Maritime ... | Okay, let's address your questions. Regarding leave, you can carry over up to 5 days of u... |
| AMB-03 | holdout | ambiguous | wrong_refusal | refused an answerable question | Hey, worried about somethin' dodgy on a ship. How do i report it & wh... | I cannot answer this question directly about reporting 'dodgy' situations on a ship. Howe... |

## 6. Can the judge be trusted?

- Facts accepted by the deterministic matcher need no LLM. The LLM fact-check rescued 1 paraphrased facts in the final run, each confirmed in both prompt orders.
- **Judge canaries:** 16 answers with known truth (correct/wrong number x concise/padded with filler). LLM-only judge accuracy 94% with 0 false accepts; full judge (deterministic + LLM) 100% with 0 false accepts. Details: [judge_canaries.json](judge_canaries.json).
- Answer citations matched the expected source document in 75% of answerable cases; the expected document reached the model in 100%.

## 7. Limitations (read before trusting the numbers)

- The eval set, the agent and the judge all use the same small model. Deterministic checks (verbatim fact validation, number grounding, refusal detection) limit the damage, but cases the generator cannot imagine are not tested.
- The held-out split is small (8 cases), so one case moves it by 12 points.
- 'Grounded' means every number in the answer appears in the retrieved evidence or tool output and at least one valid document is cited. A wrong claim with no numbers in it can still pass that check.
- Refusal is detected from the contract flag or refusal phrasing; an answer that half-refuses and then guesses is counted as an answer and judged on facts and grounding.

## 8. Cost of this run

193 LLM calls, 233,643 tokens, 756.1s of model time, 768.1s wall clock (budget: 2500000 tokens).

| Stage | Calls | Tokens | Seconds |
|---|---|---|---|
| intake | 6 | 5,721 | 46.38 |
| generate | 5 | 4,710 | 66.94 |
| guard | 14 | 16,347 | 53.05 |
| evalgen | 19 | 9,691 | 74.93 |
| agent | 101 | 181,953 | 489.68 |
| judge | 46 | 13,242 | 20.59 |
| optimize | 2 | 1,979 | 4.44 |
