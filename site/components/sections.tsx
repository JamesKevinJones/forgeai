import { GithubMark } from "@/components/brand-icons";
import { CopyCommand } from "@/components/copy-command";
import { blob, PORTFOLIO, REPO } from "@/lib/site";
import { pct, type SiteData } from "@/lib/data";

/* Hazard tape lives here and nowhere else, or it stops reading as a warning. */
export function Refusals({ items }: { items: SiteData["refusals"] }) {
  return (
    <section aria-labelledby="refusals-title" className="group/band relative my-12 border-y border-line bg-ink-2">
      <div aria-hidden className="hazard hazard-live h-2 opacity-90" />
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h2 id="refusals-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
          What it refuses
        </h2>
        <p className="mt-4 max-w-2xl leading-relaxed text-mute">
          Real declines from the eval runs: questions outside the documents or the brief&apos;s scope. A good refusal
          says no and says where to go next. It doesn&apos;t guess.
        </p>
        <ul className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-2">
          {items.map((r) => (
            <li key={r.id} className="rounded-2xl border border-line bg-ink p-5">
              <p className="text-bone">{r.question}</p>
              <p className="artifact mt-3 border-l-2 border-neon pl-3 text-bone/85">{r.answer}</p>
              <p className="label mt-3 text-mute">{r.id}</p>
            </li>
          ))}
        </ul>
      </div>
      <div aria-hidden className="hazard hazard-live h-2 opacity-90" />
    </section>
  );
}

export function Versus({ data }: { data: SiteData }) {
  const f = data.hr.final;
  const b = data.base;
  const rows: [string, number, number][] = [
    ["Held-out split", f.holdout_pass_rate, b.holdout_pass_rate],
    ["Dev split", f.dev_pass_rate, b.dev_pass_rate],
    ["Answer accuracy", f.answer_accuracy, b.answer_accuracy],
    ["Refused when it should", f.refusal_accuracy, b.refusal_accuracy],
    ["Grounded answers", f.groundedness, b.groundedness],
    ["Cited the right document", f.citation_source_match, b.citation_source_match],
  ];
  const reg = Object.entries(data.regCounts);

  return (
    <section aria-labelledby="versus-title" className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[1.3fr_1fr]">
        <div>
          <h2 id="versus-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
            Against a prompt written by hand
          </h2>
          <p className="mt-4 max-w-xl leading-relaxed text-mute">
            The same HR eval set, scored by the same judge. The hand-written agent passed {b.passed} of {b.n}; the
            factory&apos;s passed {f.passed}. A careful person still wins on held-out answers. The factory&apos;s edge
            is that it builds, tests and documents the agent in about {data.hr.minutes} minutes without that person.
          </p>
          <div className="mt-8 overflow-x-auto">
            <table className="w-full min-w-[18rem] text-left text-sm">
              <thead>
                <tr className="border-b border-line">
                  <th scope="col" className="py-2 pr-4 font-normal text-mute">
                    HR eval set
                  </th>
                  <th scope="col" className="py-2 pr-4 text-right font-normal text-mute">
                    Factory
                  </th>
                  <th scope="col" className="py-2 text-right font-normal text-mute">
                    By hand
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map(([k, a, h]) => (
                  <tr key={k}>
                    <th scope="row" className="py-2 pr-4 font-normal text-bone/85">
                      {k}
                    </th>
                    <td className={`num py-2 pr-4 text-right font-mono ${a > h ? "text-bone" : "text-mute"}`}>{pct(a)}</td>
                    <td className={`num py-2 text-right font-mono ${h > a ? "text-bone" : "text-mute"}`}>{pct(h)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <a
            href={blob("baselines/hr_handwritten/COMPARISON.md")}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-4 inline-flex min-h-11 items-center text-sm text-bone underline decoration-line hover:text-neon"
          >
            How the comparison was run
          </a>
        </div>

        <div>
          <h3 className="font-display text-2xl font-semibold tracking-tight text-bone">When the documents change</h3>
          <p className="mt-4 leading-relaxed text-mute">
            <span className="font-mono text-bone">forgeai regress</span> rebuilt the HR agent from edited documents and
            re-ran the old eval set. It tells a real regression apart from an expectation the new documents made stale.
          </p>
          <dl className="mt-6 divide-y divide-line border-y border-line">
            {reg.map(([k, v]) => (
              <div key={k} className="flex items-baseline justify-between gap-4 py-2">
                <dt className="text-sm text-bone/85">{k}</dt>
                <dd className="num font-mono text-bone">{v}</dd>
              </div>
            ))}
          </dl>
          <a
            href={blob("runs/hr_regression/regression.md")}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-4 inline-flex min-h-11 items-center text-sm text-bone underline decoration-line hover:text-neon"
          >
            Read the regression report
          </a>
        </div>
      </div>
    </section>
  );
}

const FAILS = [
  "One model writes the eval set, runs the agent and judges it. The deterministic checks limit how far it grades its own homework, but they can't add cases the generator never imagined.",
  "The held-out split is about eight cases. HR scored 88% on dev and 62.5% held-out; that gap is the real generalisation number.",
  "\"Grounded\" is checked on numbers and citations. A wrong claim with no number in it can pass.",
  "The prompt linter checks numbers, not names. The procurement prompt tells users to contact a \"Logistics Team\" that no document mentions.",
  "A post-benchmark check asked for 4 units of DK-7102. The agent's USD 1,552.00 was right, but it multiplied without calling the attached calculator, so that arithmetic went unchecked.",
  "Hand-testing found the HR agent answering a sick-leave question with annual-leave figures. Follow-up questions are weak: history reaches retrieval, not the tools.",
];

export function StillFails() {
  return (
    <section aria-labelledby="fails-title" className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
      <h2 id="fails-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
        What still fails
      </h2>
      <ol className="mt-8 grid grid-cols-1 gap-x-10 gap-y-6 md:grid-cols-2">
        {FAILS.map((t, i) => (
          <li key={i} className="flex gap-4 border-t border-line pt-4">
            <span className="label num shrink-0 text-mute">{String(i + 1).padStart(2, "0")}</span>
            <p className="leading-relaxed text-bone/85">{t}</p>
          </li>
        ))}
      </ol>
      <a
        href={`${REPO}#known-limitations`}
        target="_blank"
        rel="noopener noreferrer"
        className="mt-8 inline-flex min-h-11 items-center text-sm text-bone underline decoration-line hover:text-neon"
      >
        Full list in the README
      </a>
    </section>
  );
}

const STEPS: [string, string[]][] = [
  ["Pull the models and install", ["ollama pull gemma3:4b", "ollama pull nomic-embed-text", "uv sync"]],
  [
    "Build an agent from a brief and a folder",
    ["uv run forgeai build --brief path\\to\\brief.txt --docs path\\to\\docs --out runs\\review --unattended"],
  ],
  ["Chat with a built agent", ["uv run forgeai chat runs\\procurement\\agent.json"]],
  ["Unit tests and an offline audit of the saved scores (no model needed)", ["uv run pytest -q", "uv run python scripts/verify_submission.py"]],
];

export function RunIt() {
  return (
    <section id="run" aria-labelledby="run-title" className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
      <h2 id="run-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
        Run it on your own documents
      </h2>
      <p className="mt-4 max-w-2xl leading-relaxed text-mute">
        Needs Ollama and uv. Run the commands from the repository folder. A build takes 25 to 45 minutes on a 6 GB
        laptop GPU. Documents can be PDF, Markdown, text or CSV.
      </p>
      <ol className="mt-10 grid grid-cols-1 gap-8 lg:grid-cols-2">
        {STEPS.map(([title, cmds], i) => (
          <li key={title}>
            <p className="text-bone">
              <span className="label num mr-3 text-mute">{i + 1}</span>
              {title}
            </p>
            <div className="mt-3 space-y-2">
              {cmds.map((c) => (
                <CopyCommand key={c} cmd={c} />
              ))}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-10 text-sm text-mute sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>ForgeAI, built for the OceanAI assignment. Every number on this page is read from a committed run file.</p>
        <div className="flex flex-wrap items-center gap-x-5">
          <a href={blob("docs/evaluation.pdf")} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center hover:text-bone">
            Evaluation PDF
          </a>
          <a href={`${REPO}/raw/main/demo/forgeai-walkthrough.mp4`} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center hover:text-bone">
            Demo video
          </a>
          <a href={REPO} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-2 hover:text-bone">
            <GithubMark size={15} />
            GitHub
          </a>
          <a href={PORTFOLIO} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center hover:text-bone">
            Portfolio
          </a>
        </div>
      </div>
    </footer>
  );
}
