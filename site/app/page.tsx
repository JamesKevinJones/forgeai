import { EvalExplorer, type EvalRow } from "@/components/eval-explorer";
import { OverruleStepper } from "@/components/overrule";
import { Results } from "@/components/results";
import { Refusals, RunIt, SiteFooter, StillFails, Versus } from "@/components/sections";
import { SiteHeader } from "@/components/site-header";
import { Stages, type Stage } from "@/components/stages";
import { MagneticButton } from "@/components/ui/magnetic-button";
import { loadSite, pct } from "@/lib/data";
import { REPO } from "@/lib/site";

export default function Page() {
  const d = loadSite();
  const { hr, procurement } = d;
  const byId = Object.fromEntries(d.overrules.map((o) => [o.id, o]));
  const reverted = procurement.log.filter((it) => !it.kept).length;

  const stages: Stage[] = [
    {
      name: "Intake",
      does: "Reads the brief, asks at most five clarifying questions, and turns the answers into a requirements file a person can approve.",
      check: "Topics named in the brief are pulled out by code and merged in, so the model can't quietly drop one.",
      excerpt: [
        { label: "Brief", text: d.intake.brief },
        { label: "Questions asked", text: `${d.intake.asked}` },
        { label: "First question", text: d.intake.first },
      ],
      source: "runs/hr/requirements.json",
    },
    {
      name: "Groundability guard",
      does: "Before building anything, checks that the documents can actually support each topic in the brief.",
      check: "The cited quote must exist in the document and contain the topic's own words.",
      excerpt: [
        { label: "Topics checked", text: `${d.guard.checked}` },
        { label: "Model said supported", text: `${d.guard.llmSupported}` },
        { label: "Guard confirmed", text: `${d.guard.supported}` },
        { label: "Example verdict", text: byId.guard.verdict[0].text },
      ],
      source: "runs/hr/requirements.json",
    },
    {
      name: "Agent generator",
      does: "Writes the system prompt, retrieval settings, output contract and tool list as one declarative agent file.",
      check: "Tools pass a gate on brief intent and document evidence; the prompt linter strips numbers no document contains.",
      excerpt: [
        ...procurement.tools.map((t) => ({ label: t.tool, text: t.decision })),
        { label: "Linter (HR)", text: byId.lint.verdict[0].text },
      ],
      source: "runs/procurement/tool_selection.json",
    },
    {
      name: "Eval generator",
      does: "Writes answerable, multi-document, ambiguous, out-of-scope and uncovered cases from the documents, then splits them into dev and held-out.",
      check: "Every key fact must appear in its source passage, or it is dropped.",
      excerpt: d.evalStats.map((s) => ({
        label: s.id,
        text: `${s.total} cases (${s.byCategory.map(([k, n]) => `${n} ${k.replace("_", " ")}`).join(", ")}); ${s.dropped} facts dropped`,
      })),
      source: "runs/procurement/evalset.json",
    },
    {
      name: "Judge",
      does: "Scores each answer on facts, refusals, citations and grounding.",
      check: "Numbers and units are matched in the same sentence first; the model is asked in both prompt orders only when that isn't enough.",
      excerpt: [hr, procurement].map((r) => ({
        label: `${r.id} canaries`,
        text: `LLM-only ${pct(r.canaries.llmOnly)}, full judge ${pct(r.canaries.full)} (${r.canaries.n} planted answers)`,
      })),
      source: "runs/procurement/judge_canaries.json",
    },
    {
      name: "Critic loop",
      does: "Sorts dev failures into retrieval misses, wrong refusals, hallucinations and prompt defects, then proposes one fix per bucket. At most three rounds.",
      check: "A change is kept only if the dev score strictly improves. Every change is logged, kept or not.",
      excerpt: procurement.log.map((it) => ({
        label: `Iteration ${it.iteration}`,
        text: `dev ${pct(it.dev_before)} -> ${pct(it.dev_after)}, ${it.kept ? "kept" : "reverted"}`,
      })),
      source: "runs/procurement/iteration_log.json",
    },
    {
      name: "Report",
      does: "Writes the requirements, the agent, the eval set, every iteration and an honest report into one run folder.",
      check: "Held-out scores are reported next to dev, and the stop reason is written down.",
      excerpt: [hr, procurement].map((r) => ({
        label: r.id,
        text: `dev ${pct(r.final.dev_pass_rate)}, held-out ${pct(r.final.holdout_pass_rate)}. ${r.stop}`,
      })),
      source: "runs/hr/report.md",
    },
  ];

  const rows: EvalRow[] = [hr, procurement].flatMap((r) =>
    r.results.map((x) => ({
      run: r.id,
      id: x.id,
      category: x.category,
      split: x.split,
      question: x.question,
      answer: x.answer,
      citations: x.citations,
      passed: x.passed,
      reason: x.reason,
      expectRefusal: x.expect_refusal,
    })),
  );

  return (
    <>
      <SiteHeader />
      <main id="main">
        <section id="top" aria-labelledby="hero-title" className="mx-auto max-w-6xl px-4 pb-20 pt-32 sm:px-6 sm:pt-36">
          <div className="grid grid-cols-1 gap-12 lg:grid-cols-[1fr_1.25fr] lg:items-start">
            <div>
              <h1 id="hero-title" className="font-display text-5xl font-semibold leading-[1.02] tracking-tight text-bone sm:text-6xl">
                The model drafts.
                <br />
                <span className="text-neon">The code decides.</span>
              </h1>
              <p className="mt-6 max-w-md text-lg leading-relaxed text-bone/85">
                ForgeAI turns a one-paragraph brief and a folder of documents into a tested agent. A 4B local model does
                the writing. Every claim it makes passes a deterministic check before anything ships.
              </p>
              <p className="mt-4 max-w-md leading-relaxed text-mute">
                Here are five times the check overruled the model in the committed runs. Use the arrow keys
                to step through them.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <MagneticButton href="#results">See the two runs</MagneticButton>
                <MagneticButton href={REPO} external variant="ghost">
                  Read the source
                </MagneticButton>
              </div>
              <p className="artifact mt-8 text-mute">
                {procurement.results.length + hr.results.length} eval cases · {reverted} critic changes reverted ·{" "}
                {(hr.calls + procurement.calls).toLocaleString("en-US")} model calls
              </p>
            </div>
            <OverruleStepper items={d.overrules} />
          </div>
        </section>

        <section id="demo" aria-labelledby="demo-title" className="mx-auto max-w-6xl px-4 pb-8 sm:px-6">
          <h2 id="demo-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
            The five-minute walkthrough
          </h2>
          <p className="mt-4 max-w-2xl leading-relaxed text-mute">
            A captioned terminal replay: the HR brief going in, the guard flagging what the documents can&apos;t
            support, live chat calls against the built agents, and the recorded iteration scores. The narration is
            synthesised and printed on screen.
          </p>
          {/* preload="metadata": 6 MB file, fetched only when someone presses play. */}
          <video
            controls
            playsInline
            preload="metadata"
            src={`${process.env.NEXT_PUBLIC_BASE_PATH ?? "/forgeai"}/forgeai-walkthrough.mp4`}
            className="mt-8 aspect-[16/10] w-full rounded-3xl border border-line bg-ink-2"
          >
            <a href={`${REPO}/raw/main/demo/forgeai-walkthrough.mp4`}>Download the walkthrough (MP4)</a>
          </video>
        </section>

        <Stages stages={stages} />
        <Refusals items={d.refusals} />
        <Results runs={[hr, procurement]} model={d.model} />
        <Versus data={d} />
        <EvalExplorer
          rows={rows}
          runs={[
            ["hr", hr.agent],
            ["procurement", procurement.agent],
          ]}
        />
        <StillFails />
        <RunIt />
      </main>
      <SiteFooter />
    </>
  );
}
