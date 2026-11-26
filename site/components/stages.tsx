"use client";

import { useEffect, useRef } from "react";
import { gsap, ScrollTrigger, useGSAP } from "@/lib/gsap";
import { EASE, MQ, SCROLL } from "@/lib/animation-constants";
import { useLenis } from "@/components/lenis-provider";
import { blob } from "@/lib/site";

export type Stage = {
  name: string;
  does: string;
  check: string;
  excerpt: { label: string; text: string }[];
  source: string;
};

/** Must match the `walk` variant in globals.css: wide, tall, and motion allowed. */
const WALK = `${MQ.walkthrough} and ${MQ.motion}`;

/**
 * Pinned horizontal walkthrough of the seven stages. Pin the outer wrapper, scrub the inner
 * track (house rule). Below the walk breakpoint, or with reduced motion, the panels stack
 * and nothing is pinned. Keyboard focus inside a panel scrolls the page to that panel.
 */
export function Stages({ stages }: { stages: Stage[] }) {
  const wrap = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLOListElement>(null);
  const bar = useRef<HTMLSpanElement>(null);
  // Read inside the focus handler. Not a useGSAP dependency: re-running useGSAP does not
  // revert the previous context, so a dependency here stacked a second pin on the same
  // element (seen in testing as a 2800px transform that doubled on every refresh).
  const lenis = useLenis();
  const lenisRef = useRef(lenis);
  useEffect(() => {
    lenisRef.current = lenis;
  }, [lenis]);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(WALK, () => {
        const el = track.current!;
        const distance = () => el.scrollWidth - window.innerWidth;
        const panels = gsap.utils.toArray<HTMLElement>("[data-stage]", el);
        const points = () => panels.map((p) => gsap.utils.clamp(0, 1, p.offsetLeft / distance()));
        // Initial pose from GSAP, not a Tailwind scale class (that stacks with GSAP's transform).
        gsap.set(bar.current, { scaleX: 0, transformOrigin: "0% 50%" });

        const tween = gsap.to(el, {
          x: () => -distance(),
          ease: EASE.scrub,
          scrollTrigger: {
            trigger: wrap.current,
            // Pin when the section's top reaches the viewport top; hold for exactly the
            // track's overflow so the last panel lands flush right as the pin releases.
            start: "top top",
            end: () => `+=${distance()}`,
            pin: true,
            anticipatePin: 1,
            scrub: SCROLL.scrub,
            invalidateOnRefresh: true,
            // Settle on a panel so nobody reads two halves.
            snap: { snapTo: (v) => gsap.utils.snap(points(), v), delay: 0.15, duration: { min: 0.3, max: 0.6 }, ease: EASE.smooth },
            // Progress hairline mirrors the scrub; same trigger, no second ScrollTrigger.
            onUpdate: (self) => gsap.set(bar.current, { scaleX: self.progress }),
          },
        });

        // Tabbing into an off-screen panel: scroll the page to where that panel sits.
        const onFocus = (e: FocusEvent) => {
          const panel = (e.target as HTMLElement).closest<HTMLElement>("[data-stage]");
          const st = tween.scrollTrigger;
          if (!panel || !st) return;
          const y = st.start + gsap.utils.clamp(0, 1, panel.offsetLeft / distance()) * (st.end - st.start);
          if (Math.abs(window.scrollY - y) < 4) return;
          if (lenisRef.current) lenisRef.current.scrollTo(y, { immediate: true });
          else window.scrollTo(0, y);
          ScrollTrigger.update();
          st.getTween()?.progress(1);
        };
        el.addEventListener("focusin", onFocus);
        return () => {
          el.removeEventListener("focusin", onFocus);
          gsap.set(bar.current, { clearProps: "transform" });
        };
      });
      return () => mm.revert();
    },
    { scope: wrap },
  );

  return (
    <section id="stages" aria-labelledby="stages-title" className="relative">
      {/* overflow-clip, not hidden: hidden lets the browser scroll the pin sideways on focus. */}
      <div ref={wrap} className="walk:h-dvh walk:overflow-clip">
        <div className="mx-auto max-w-6xl px-4 pt-24 sm:px-6 walk:absolute walk:inset-x-0 walk:top-0 walk:z-10 walk:pt-24">
          <h2 id="stages-title" className="font-display text-3xl font-semibold tracking-tight text-bone sm:text-4xl">
            Seven stages, each with a check the model can&apos;t talk past
          </h2>
          <div className="relative mt-4 hidden h-px bg-line walk:block" aria-hidden>
            <span ref={bar} className="absolute inset-0 origin-left bg-neon" />
          </div>
        </div>

        <ol
          ref={track}
          className="mx-auto mt-10 grid max-w-6xl grid-cols-1 gap-5 px-4 pb-24 sm:px-6 md:grid-cols-2 walk:mx-0 walk:mt-0 walk:flex walk:h-full walk:max-w-none walk:w-max walk:items-center walk:gap-6 walk:px-[max(1.5rem,calc((100vw-72rem)/2))] walk:pb-0 walk:pt-28"
        >
          {stages.map((s, i) => (
            <li
              key={s.name}
              data-stage={i}
              className="mesh flex flex-col rounded-3xl border border-line bg-ink-2 p-6 walk:h-[min(34rem,64vh)] walk:w-[min(34rem,42vw)] walk:shrink-0"
            >
              <p className="label num text-mute">
                Stage {i + 1} of {stages.length}
              </p>
              <h3 className="mt-2 font-display text-2xl font-semibold tracking-tight text-bone">{s.name}</h3>
              <p className="mt-3 leading-relaxed text-bone/85">{s.does}</p>
              <p className="mt-3 text-sm leading-relaxed text-neon">
                <span className="sr-only">Deterministic check: </span>
                {s.check}
              </p>
              <dl className="mt-5 space-y-2 border-t border-line pt-4 walk:overflow-y-auto">
                {s.excerpt.map((x) => (
                  <div key={x.label} className="grid grid-cols-[minmax(0,9rem)_1fr] gap-3">
                    <dt className="text-xs leading-6 text-mute">{x.label}</dt>
                    <dd className="artifact text-bone/90 [overflow-wrap:anywhere]">{x.text}</dd>
                  </div>
                ))}
              </dl>
              <a
                href={blob(s.source)}
                target="_blank"
                rel="noopener noreferrer"
                className="artifact mt-auto pt-4 text-mute underline decoration-line hover:text-bone"
              >
                {s.source}
              </a>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
