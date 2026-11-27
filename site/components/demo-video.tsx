"use client";

import { useRef } from "react";
import { REPO } from "@/lib/site";

type GoatCounter = { count?: (vars: { path: string; title?: string; event?: boolean }) => void };

/**
 * The walkthrough player. On the first play of a page view it records one GoatCounter event
 * ("demo-video-play"), so plays can be counted separately from page views. Without the
 * GoatCounter script (no site code, blocked, or localhost) it does nothing.
 */
export function DemoVideo({ src }: { src: string }) {
  const counted = useRef(false);

  const onPlay = () => {
    if (counted.current) return;
    counted.current = true;
    (window as unknown as { goatcounter?: GoatCounter }).goatcounter?.count?.({
      path: "demo-video-play",
      title: "Demo video played",
      event: true,
    });
  };

  return (
    // preload="metadata": 6 MB file, fetched only when someone presses play.
    <video
      controls
      playsInline
      preload="metadata"
      src={src}
      onPlay={onPlay}
      className="mt-8 aspect-[16/10] w-full rounded-3xl border border-line bg-ink-2"
    >
      <a href={`${REPO}/raw/main/demo/forgeai-walkthrough.mp4`}>Download the walkthrough (MP4)</a>
    </video>
  );
}
