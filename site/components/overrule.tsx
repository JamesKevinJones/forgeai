"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { gsap, useGSAP } from "@/lib/gsap";
import { DURATION, EASE, MQ } from "@/lib/animation-constants";
import { blob } from "@/lib/site";
import type { Overrule } from "@/lib/data";

/**
 * Before/after stepper over five real overrules. Left of the rule: what the model claimed
 * (bone and mute). Right: what the deterministic check decided (neon). Tabs follow the
 * WAI-ARIA tabs pattern: arrow keys move, Home/End jump, focus follows selection.
 */
export function OverruleStepper({ items }: { items: Overrule[] }) {
  const [active, setActive] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const mark = useRef<HTMLSpanElement>(null);

  // The one motion here: the neon verdict bar draws down when the step changes, so the eye
  // lands on the verdict. Copy itself never animates.
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        gsap.fromTo(
          mark.current,
          { scaleY: 0, transformOrigin: "50% 0%" },
          { scaleY: 1, duration: DURATION.slow, ease: EASE.expoOut },
        );
      });
      return () => mm.revert();
    },
    // revertOnUpdate: without it each step change leaves the previous matchMedia alive.
    { dependencies: [active], revertOnUpdate: true },
  );

  const go = (i: number) => {
    const next = (i + items.length) % items.length;
    setActive(next);
    tabs.current[next]?.focus();
  };

  const onKey = (e: KeyboardEvent) => {
    const map: Record<string, number> = { ArrowRight: active + 1, ArrowLeft: active - 1, Home: 0, End: items.length - 1 };
    if (e.key in map) {
      e.preventDefault();
      go(map[e.key]);
    }
  };

  const o = items[active];

  return (
    <div className="mesh rounded-3xl border border-line bg-ink-2/80 p-5 backdrop-blur-sm sm:p-7">
      <div className="flex items-center justify-between gap-3">
        <div role="tablist" aria-label="Five overrules from the committed runs" onKeyDown={onKey} className="flex flex-wrap gap-2">
          {items.map((it, i) => (
            <button
              key={it.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              role="tab"
              id={`tab-${it.id}`}
              aria-selected={i === active}
              aria-controls={`panel-${it.id}`}
              tabIndex={i === active ? 0 : -1}
              onClick={() => setActive(i)}
              className={`label min-h-11 rounded-full border px-3.5 transition-colors ${
                i === active ? "border-neon bg-neon text-ink" : "border-line text-mute hover:border-bone hover:text-bone"
              }`}
            >
              {it.stage}
            </button>
          ))}
        </div>
      </div>

      <div
        role="tabpanel"
        id={`panel-${o.id}`}
        aria-labelledby={`tab-${o.id}`}
        tabIndex={0}
        className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-2 md:gap-8"
      >
        <div>
          <p className="label text-mute">The model said</p>
          <dl className="mt-3 space-y-3">
            {o.claim.map((c) => (
              <div key={c.label}>
                <dt className="text-xs text-mute">{c.label}</dt>
                <dd className="artifact mt-1 text-bone/90 [overflow-wrap:anywhere]">{c.text}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="relative pl-5">
          <span ref={mark} aria-hidden className="absolute left-0 top-0 h-full w-[3px] rounded-full bg-neon" />
          <p className="label text-neon">The code decided</p>
          <dl className="mt-3 space-y-3">
            {o.verdict.map((v, i) => (
              <div key={v.label + i}>
                <dt className="text-xs text-mute">{v.label}</dt>
                <dd className="artifact mt-1 text-neon [overflow-wrap:anywhere]">{v.text}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-5 text-sm leading-relaxed text-mute">{o.gloss}</p>
        </div>
      </div>

      <div className="mt-6 flex items-center justify-between gap-4 border-t border-line pt-4">
        <a
          href={blob(o.source.split(" ")[0])}
          target="_blank"
          rel="noopener noreferrer"
          className="artifact truncate text-mute underline decoration-line hover:text-bone"
        >
          {o.source}
        </a>
        <div className="flex shrink-0 items-center gap-2">
          <span className="label num text-mute" aria-live="polite">
            {active + 1} / {items.length}
          </span>
          <button
            type="button"
            aria-label="Previous overrule"
            onClick={() => go(active - 1)}
            className="grid size-11 place-items-center rounded-full border border-line text-bone hover:border-neon hover:text-neon"
          >
            <ArrowLeft size={16} aria-hidden />
          </button>
          <button
            type="button"
            aria-label="Next overrule"
            onClick={() => go(active + 1)}
            className="grid size-11 place-items-center rounded-full border border-line text-bone hover:border-neon hover:text-neon"
          >
            <ArrowRight size={16} aria-hidden />
          </button>
        </div>
      </div>
    </div>
  );
}
