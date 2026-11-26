# Factory vs hand-written baseline (HR)

`agent.json` here is an HR agent written by hand: same model, same documents, same retrieval
defaults, no tools. It was scored on the factory's own generated eval set
(`runs/hr/evalset.json`) with the same judge:

```powershell
uv run forgeai eval baselines/hr_handwritten/agent.json --evalset runs/hr/evalset.json --out baselines/hr_handwritten/eval_on_factory_evalset.json
```

| | Factory agent (`runs/hr/agent.json`) | Hand-written |
|---|---|---|
| All cases | 20/25 (80%) | 22/25 (88%) |
| Dev | 15/17 (88%) | 15/17 (88%) |
| Held-out | 5/8 (62.5%) | 7/8 (87.5%) |
| Refusal accuracy | 100% | 89% |
| Grounded | 96% | 100% |

## Where the hand-written agent wins
- **Half-refusals.** The factory agent opened three correct answers with "I cannot answer this
  question…" (ANS-09, MUL-02, AMB-03). The hand-written prompt says to decline only when the
  excerpts don't answer, and to keep it brief.
- **Invented section numbers.** The factory agent cited "section 2.2" (MUL-03). The hand-written
  prompt says "Do not invent section numbers or policy codes".

## Where the factory wins
- **UNC-03 (salary schedule).** The hand-written agent answered with the travel policy's
  "next monthly payroll cycle", which says nothing about salary dates. The factory agent declined,
  because its groundability guard put salary credit dates on the uncovered list.

## Caveat
I wrote this prompt after watching the factory's runs, so I already knew its failure modes. This
is an informed, optimistic human baseline, not a blind one. What it shows is that both factory
weaknesses are fixable with one sentence each in the prompt, and the critic loop did not find those
sentences in three iterations.
