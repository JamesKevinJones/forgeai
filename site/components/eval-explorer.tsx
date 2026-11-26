"use client";

import { useMemo, useState } from "react";

export type EvalRow = {
  run: string;
  id: string;
  category: string;
  split: string;
  question: string;
  answer: string;
  citations: string[];
  passed: boolean;
  reason: string;
  expectRefusal: boolean;
};

type Filter = { run: string; result: string; split: string };

function Segmented({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: [string, string][];
  onChange: (v: string) => void;
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="label mb-2 text-mute">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map(([v, text]) => (
          <label
            key={v}
            className={`inline-flex min-h-11 cursor-pointer items-center rounded-full border px-4 text-sm transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-neon ${
              value === v ? "border-bone bg-bone text-ink" : "border-line text-mute hover:text-bone"
            }`}
          >
            <input type="radio" name={label} value={v} checked={value === v} onChange={() => onChange(v)} className="sr-only" />
            {text}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function EvalExplorer({ rows, runs }: { rows: EvalRow[]; runs: [string, string][] }) {
  const [f, setF] = useState<Filter>({ run: "all", result: "all", split: "all" });

  const shown = useMemo(
    () =>
      rows.filter(
        (r) =>
          (f.run === "all" || r.run === f.run) &&
          (f.split === "all" || r.split === f.split) &&
          (f.result === "all" || (f.result === "pass") === r.passed),
      ),
    [rows, f],
  );
  const passed = shown.filter((r) => r.passed).length;

  return (
    <section id="evals" aria-labelledby="evals-title" className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
      <h2 id="evals-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
        Every eval case, with the agent&apos;s actual answer
      </h2>
      <p className="mt-4 max-w-2xl leading-relaxed text-mute">
        Failures stay in. Open a row to read the question, the answer the shipped agent gave, its citations and, for a
        failure, the judge&apos;s reason.
      </p>

      <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-3">
        <Segmented label="Run" value={f.run} options={[["all", "Both"], ...runs]} onChange={(run) => setF({ ...f, run })} />
        <Segmented
          label="Result"
          value={f.result}
          options={[
            ["all", "All"],
            ["pass", "Passed"],
            ["fail", "Failed"],
          ]}
          onChange={(result) => setF({ ...f, result })}
        />
        <Segmented
          label="Split"
          value={f.split}
          options={[
            ["all", "All"],
            ["dev", "Dev"],
            ["holdout", "Held-out"],
          ]}
          onChange={(split) => setF({ ...f, split })}
        />
      </div>

      <p className="label num mt-8 text-mute" aria-live="polite">
        {shown.length} cases, {passed} passed
      </p>

      <ul className="mt-3 divide-y divide-line border-y border-line">
        {shown.map((r) => (
          <li key={`${r.run}-${r.id}`}>
            <details className="group">
              <summary className="flex cursor-pointer list-none items-start gap-3 py-4 [&::-webkit-details-marker]:hidden">
                <span
                  className={`label mt-0.5 w-12 shrink-0 ${r.passed ? "text-neon" : "text-mute"}`}
                >
                  {r.passed ? "pass" : "fail"}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-bone/90 group-open:text-bone">{r.question}</span>
                  <span className="artifact mt-1 block text-xs text-mute">
                    {r.run} · {r.id} · {r.category.replace("_", " ")} · {r.split}
                    {r.expectRefusal ? " · should refuse" : ""}
                  </span>
                </span>
                <span aria-hidden className="mt-1 shrink-0 text-mute transition-transform group-open:rotate-45">
                  +
                </span>
              </summary>
              <div className="mb-5 ml-0 rounded-2xl border border-line bg-ink-2 p-4 sm:ml-15">
                <p className="label text-mute">Agent answer</p>
                <p className="mt-2 whitespace-pre-line leading-relaxed text-bone/90 [overflow-wrap:anywhere]">{r.answer}</p>
                {r.citations.length > 0 && (
                  <p className="artifact mt-3 text-mute">cited: {r.citations.join(", ")}</p>
                )}
                {!r.passed && r.reason && <p className="artifact mt-3 text-bone/80">judge: {r.reason}</p>}
              </div>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
