import { blob } from "@/lib/site";
import { pct, type RunSummary } from "@/lib/data";

/**
 * Iteration chart: dev (bone, solid) and held-out (mute, dashed) pass rate per critic
 * iteration. Dots on the dev line are the code's keep/revert decision: neon filled = kept,
 * hollow = reverted. A visually hidden table carries the same numbers for screen readers.
 */
function IterationChart({ run }: { run: RunSummary }) {
  const W = 320;
  const H = 150;
  const pad = { l: 34, r: 12, t: 12, b: 26 };
  const n = run.iterations.length;
  const x = (i: number) => pad.l + (n === 1 ? 0 : (i / (n - 1)) * (W - pad.l - pad.r));
  const y = (v: number) => pad.t + (1 - v) * (H - pad.t - pad.b);
  const line = (key: "dev" | "holdout") => run.iterations.map((it, i) => `${i ? "L" : "M"}${x(i)},${y(it[key])}`).join(" ");

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-labelledby={`chart-${run.id}`}>
        <title id={`chart-${run.id}`}>
          {`Pass rate by iteration for ${run.agent}: dev and held-out.`}
        </title>
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <line x1={pad.l} x2={W - pad.r} y1={y(v)} y2={y(v)} stroke="var(--color-line)" strokeWidth="1" />
            <text x={pad.l - 6} y={y(v) + 4} textAnchor="end" className="fill-mute font-mono text-[10px]">
              {v * 100}%
            </text>
          </g>
        ))}
        {run.iterations.map((it, i) => (
          <text key={it.n} x={x(i)} y={H - 6} textAnchor="middle" className="fill-mute font-mono text-[10px]">
            it {it.n}
          </text>
        ))}
        <path d={line("holdout")} fill="none" stroke="var(--color-mute)" strokeWidth="1.5" strokeDasharray="4 4" />
        <path d={line("dev")} fill="none" stroke="var(--color-bone)" strokeWidth="1.75" />
        {run.iterations.map((it, i) => (
          <circle
            key={it.n}
            cx={x(i)}
            cy={y(it.dev)}
            r="4.5"
            fill={it.kept ? "var(--color-neon)" : "var(--color-ink-2)"}
            stroke={it.kept ? "var(--color-neon)" : "var(--color-mute)"}
            strokeWidth="1.5"
          />
        ))}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-mute">
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-0.5 w-4 bg-bone" /> dev
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-0 w-4 border-t border-dashed border-mute" /> held-out
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="size-2 rounded-full bg-neon" /> kept
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="size-2 rounded-full border border-mute" /> reverted
        </span>
      </figcaption>
      <table className="sr-only">
        <caption>Scores per iteration</caption>
        <thead>
          <tr>
            <th>Iteration</th>
            <th>Dev</th>
            <th>Held-out</th>
            <th>Decision</th>
          </tr>
        </thead>
        <tbody>
          {run.iterations.map((it) => (
            <tr key={it.n}>
              <td>{it.n}</td>
              <td>{pct(it.dev)}</td>
              <td>{pct(it.holdout)}</td>
              <td>{it.kept ? "kept" : "reverted"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

function RunCard({ run }: { run: RunSummary }) {
  const f = run.final;
  const rows: [string, string][] = [
    ["Eval cases passed", `${f.passed} / ${f.n}`],
    ["Dev split", pct(f.dev_pass_rate)],
    ["Held-out split", pct(f.holdout_pass_rate)],
    ["Refused when it should", pct(f.refusal_accuracy)],
    ["Grounded answers", pct(f.groundedness)],
  ];
  const attached = run.tools.filter((t) => t.decision.startsWith("attached")).map((t) => t.tool);
  const notAttached = run.tools.filter((t) => !t.decision.startsWith("attached")).map((t) => t.tool);

  return (
    <article className="rounded-3xl border border-line bg-ink-2 p-6">
      <p className="label text-mute">{run.domain}</p>
      <h3 className="mt-1 font-display text-2xl font-semibold tracking-tight text-bone">{run.agent}</h3>

      <dl className="mt-5 divide-y divide-line border-y border-line">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-4 py-2">
            <dt className="text-sm text-mute">{k}</dt>
            <dd className="num font-mono text-bone">{v}</dd>
          </div>
        ))}
      </dl>

      <div className="mt-6">
        <IterationChart run={run} />
      </div>

      <p className="mt-5 text-sm leading-relaxed text-mute">
        Stopped because: <span className="text-bone/85">{run.stop}</span>.
      </p>

      <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-line pt-4 text-sm">
        <div>
          <dt className="text-xs text-mute">Model calls</dt>
          <dd className="num font-mono text-bone">{run.calls.toLocaleString("en-US")}</dd>
        </div>
        <div>
          <dt className="text-xs text-mute">Tokens</dt>
          <dd className="num font-mono text-bone">{(run.tokens / 1e6).toFixed(2)}M</dd>
        </div>
        <div>
          <dt className="text-xs text-mute">Wall time</dt>
          <dd className="num font-mono text-bone">{run.minutes} min</dd>
        </div>
      </dl>

      <p className="mt-4 text-sm leading-relaxed text-mute">
        Tools attached:{" "}
        <span className="font-mono text-neon">{attached.length ? attached.join(", ") : "none"}</span>
        {notAttached.length > 0 && (
          <>
            . Left off: <span className="font-mono text-bone/70">{notAttached.join(", ")}</span>
          </>
        )}
        .
      </p>

      <a
        href={blob(`runs/${run.id}/report.md`)}
        target="_blank"
        rel="noopener noreferrer"
        className="mt-5 inline-flex min-h-11 items-center text-sm text-bone underline decoration-line hover:text-neon"
      >
        Read the full report for this run
      </a>
    </article>
  );
}

export function Results({ runs, model }: { runs: RunSummary[]; model: string }) {
  return (
    <section id="results" aria-labelledby="results-title" className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
      <h2 id="results-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
        Two demo runs on a 4B model
      </h2>
      <p className="mt-4 max-w-2xl leading-relaxed text-mute">
        Both agents were built unattended by <span className="font-mono text-bone">{model}</span> on a laptop GPU. The
        critic only sees the dev split, so the held-out number is the honest one. That split is about eight cases, so
        one case moves it by more than ten points.
      </p>
      <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {runs.map((r) => (
          <RunCard key={r.id} run={r} />
        ))}
      </div>
    </section>
  );
}
