/**
 * Build-time reader for the committed run artifacts (../runs, ../baselines). Server-only:
 * every number and quote on the page comes from these files, never from copy in a component.
 */
import { readFileSync } from "node:fs";
import path from "node:path";

const ROOT = path.resolve(process.cwd(), "..");
const read = <T,>(rel: string): T => JSON.parse(readFileSync(path.join(ROOT, rel), "utf-8")) as T;

/* ---------- raw artifact shapes (only the fields we use) ---------- */

type Scorecard = {
  iteration?: number;
  kept?: boolean;
  n: number;
  passed: number;
  pass_rate: number;
  dev_pass_rate: number;
  holdout_pass_rate: number;
  answer_accuracy: number;
  refusal_accuracy: number;
  groundedness: number;
  citation_source_match: number;
};

type Change = { category: string; step: string; change: string; why?: string };
type Iteration = {
  iteration: number;
  kept: boolean;
  changes: Change[];
  dev_before: number;
  dev_after: number;
  holdout_before: number;
  holdout_after: number;
  fixed_cases: string[];
  broken_cases: string[];
};

type Result = {
  id: string;
  category: string;
  split: "dev" | "holdout";
  question: string;
  expect_refusal: boolean;
  refused: boolean;
  answer: string;
  citations: string[];
  passed: boolean;
  reason: string;
  tool_calls?: unknown[];
};

type Ground = {
  topic: string;
  verdict: string;
  supported: boolean;
  doc: string;
  quote: string;
  llm_said_supported: boolean;
  reason: string;
};

type ToolPick = { tool: string; decision: string; gate_evidence: string; llm_justification?: string };
type Canaries = {
  n: number;
  llm_only_accuracy: number;
  full_judge_accuracy: number;
  trials: { case: string; kind: string; truth: boolean; llm_only: boolean; full_judge: boolean }[];
};
type EvalCase = { id: string; key_facts: string[]; reference_answer: string };
type Meta = {
  model: string;
  stop_reason: string;
  budget: { calls: number; total_tokens: number; wall_seconds: number };
};

/* ---------- public shapes ---------- */

export type RunId = "hr" | "procurement";

export type Overrule = {
  id: string;
  stage: string;
  /** What the model said, quoted. */
  claim: { label: string; text: string }[];
  /** What the deterministic check decided, quoted. */
  verdict: { label: string; text: string }[];
  /** One plain sentence on why the code was right. */
  gloss: string;
  source: string;
};

export type RunSummary = {
  id: RunId;
  agent: string;
  domain: string;
  final: Scorecard;
  iterations: { n: number; dev: number; holdout: number; kept: boolean; passed: number; total: number }[];
  log: Iteration[];
  stop: string;
  calls: number;
  tokens: number;
  minutes: number;
  tools: ToolPick[];
  canaries: { llmOnly: number; full: number; n: number };
  results: Result[];
};

const pct = (x: number) => `${Math.round(x * 100)}%`;

function loadRun(id: RunId, domain: string): RunSummary {
  const dir = `runs/${id}`;
  const scores = read<Scorecard[]>(`${dir}/scorecard.json`);
  const meta = read<Meta>(`${dir}/run_meta.json`);
  const agent = read<{ name: string }>(`${dir}/agent.json`);
  const can = read<Canaries>(`${dir}/judge_canaries.json`);
  return {
    id,
    agent: agent.name,
    domain,
    // The shipped agent is the last iteration the critic loop kept.
    final: scores.filter((s) => s.kept).at(-1)!,
    iterations: scores.map((s, i) => ({
      n: s.iteration ?? i,
      dev: s.dev_pass_rate,
      holdout: s.holdout_pass_rate,
      kept: !!s.kept,
      passed: s.passed,
      total: s.n,
    })),
    log: read<Iteration[]>(`${dir}/iteration_log.json`),
    stop: meta.stop_reason,
    calls: meta.budget.calls,
    tokens: meta.budget.total_tokens,
    minutes: Math.round(meta.budget.wall_seconds / 60),
    tools: read<ToolPick[]>(`${dir}/tool_selection.json`),
    canaries: { llmOnly: can.llm_only_accuracy, full: can.full_judge_accuracy, n: can.n },
    results: read<Result[]>(`${dir}/final_results.json`),
  };
}

export function loadSite() {
  const hr = loadRun("hr", "HR policy");
  const procurement = loadRun("procurement", "Ship spares procurement");

  /* --- The five overrules: model claim vs deterministic verdict, all from artifacts --- */
  const ground = read<{ groundability: Ground[] }>("runs/hr/requirements.json").groundability;
  const g = ground.find((x) => x.llm_said_supported && !x.supported)!;
  const unsupported = ground.filter((x) => x.llm_said_supported && !x.supported).length;

  const tool = hr.tools.find((t) => t.decision.startsWith("REJECTED"))!;

  const lint = read<{ style: string; lint_fixes: string[] }[]>("runs/hr/prompt_candidates.json")[0];
  const lintFix = lint.lint_fixes.find((f) => f.startsWith("removed"))!;
  const planted = lintFix.split(": ").slice(1).join(": ");

  const reverted = procurement.log.find((it) => !it.kept && it.dev_after < it.dev_before)!;

  const pcan = read<Canaries>("runs/procurement/judge_canaries.json");
  const falseRejects = pcan.trials.filter((t) => t.truth && !t.llm_only && t.full_judge);
  const pcases = read<{ cases: EvalCase[] }>("runs/procurement/evalset.json").cases;
  const sample = pcases.find((c) => c.id === falseRejects.find((t) => t.kind === "concise correct")?.case)!;

  const overrules: Overrule[] = [
    {
      id: "guard",
      stage: "Groundability guard",
      claim: [
        { label: "Topic", text: g.topic },
        { label: "Model: supported, citing", text: g.quote },
        { label: "Model's reason", text: g.reason },
      ],
      verdict: [{ label: "Guard", text: g.verdict }],
      gloss: `The model called ${ground.filter((x) => x.llm_said_supported).length} of ${ground.length} topic checks supported. The guard checks that the cited passage contains the topic's own words, and rejected ${unsupported} of them: things the documents never cover.`,
      source: "runs/hr/requirements.json",
    },
    {
      id: "tool",
      stage: "Tool gate",
      claim: [
        { label: "Model proposed", text: tool.tool },
        { label: "Model's reason", text: tool.llm_justification ?? "" },
      ],
      verdict: [
        { label: "Gate", text: tool.decision },
        { label: "Evidence", text: tool.gate_evidence },
      ],
      gloss: "A tool is attached only when the brief signals the need and the documents can feed it. A CSV lookup with no CSV is dead weight the agent would misuse.",
      source: "runs/hr/tool_selection.json",
    },
    {
      id: "lint",
      stage: "Prompt linter",
      claim: [{ label: "Generated system prompt contained", text: planted.replace(/\s*\[[\d.]+\]$/, "") }],
      verdict: lint.lint_fixes.map((f) => ({ label: "Linter", text: f.split(": ")[0] })),
      gloss: "The generator planted a section number that exists in no document. The linter removes every sentence whose numbers can't be found in the sources.",
      source: "runs/hr/prompt_candidates.json",
    },
    {
      id: "critic",
      stage: "Critic loop",
      claim: reverted.changes.map((c) => ({ label: `Critic (${c.category.replace("_", " ")})`, text: c.change })),
      verdict: [
        { label: "Dev score", text: `${pct(reverted.dev_before)} -> ${pct(reverted.dev_after)}` },
        { label: "Broke", text: reverted.broken_cases.join(", ") },
        { label: "Decision", text: "reverted" },
      ],
      gloss: "Every change is re-scored on the dev split. A fix that sounds right and scores worse is rolled back and logged, not kept.",
      source: `runs/procurement/iteration_log.json (iteration ${reverted.iteration})`,
    },
    {
      id: "judge",
      stage: "Judge",
      claim: [
        { label: "Key fact", text: sample.key_facts[0] },
        { label: "Correct answer", text: sample.reference_answer },
        { label: "LLM-only judge", text: "fail" },
      ],
      verdict: [
        { label: "Full judge", text: "pass" },
        {
          label: "Canaries",
          text: `LLM-only ${pct(pcan.llm_only_accuracy)} vs full judge ${pct(pcan.full_judge_accuracy)} on ${pcan.n} planted answers`,
        },
      ],
      gloss: `A judge that only asks a model rejected ${falseRejects.length} correct answers. Matching numbers and units against the source first, then asking the model in both orders, got all of them right.`,
      source: "runs/procurement/judge_canaries.json",
    },
  ];

  /* --- Baseline and regression --- */
  const base = read<{ scorecard: Scorecard }>("baselines/hr_handwritten/eval_on_factory_evalset.json").scorecard;
  const regression = read<{ id: string; status: string }[]>("runs/hr_regression/regression.json");
  const regCounts = regression.reduce<Record<string, number>>((acc, r) => {
    const key = r.status.startsWith("STALE") ? "stale expectation" : r.status;
    acc[key] = (acc[key] ?? 0) + 1;
    return acc;
  }, {});

  /* --- Refusals: real declines on must-refuse cases that the judge passed --- */
  const refusals = [...hr.results, ...procurement.results]
    .filter((r) => r.expect_refusal && r.refused && r.passed)
    .filter((r) => r.answer.length < 320)
    .slice(0, 4)
    .map((r) => ({ id: r.id, question: r.question, answer: r.answer }));

  const model = read<Meta>("runs/hr/run_meta.json").model;

  /* --- Stage excerpts --- */
  const req = read<{
    brief: string;
    clarifications: { question: string; source: string }[];
  }>("runs/hr/requirements.json");
  const intake = {
    brief: req.brief,
    asked: req.clarifications.length,
    first: req.clarifications[0].question,
  };
  const guard = {
    checked: ground.length,
    supported: ground.filter((x) => x.supported).length,
    llmSupported: ground.filter((x) => x.llm_said_supported).length,
  };
  type Stats = {
    total_cases: number;
    by_category: Record<string, number>;
    facts_dropped_not_in_source: number;
    facts_dropped_restate_question: number;
    facts_dropped_too_long: number;
    cases_discarded: number;
  };
  const evalStats = (["hr", "procurement"] as const).map((id) => {
    const s = read<{ stats: Stats }>(`runs/${id}/evalset.json`).stats;
    return {
      id,
      total: s.total_cases,
      byCategory: Object.entries(s.by_category).filter(([, n]) => n > 0),
      dropped: s.facts_dropped_not_in_source + s.facts_dropped_restate_question + s.facts_dropped_too_long,
      discarded: s.cases_discarded,
    };
  });

  return { hr, procurement, overrules, base, regCounts, refusals, model, intake, guard, evalStats };
}

export type SiteData = ReturnType<typeof loadSite>;
export { pct };
