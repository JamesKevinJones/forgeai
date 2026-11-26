"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

/** A command line with a copy button. The label stays "Copy command"; only the glyph and a live message change. */
export function CopyCommand({ cmd }: { cmd: string }) {
  const [done, setDone] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(cmd);
      setDone(true);
      setTimeout(() => setDone(false), 1600);
    } catch {
      /* Clipboard blocked: the command is still selectable text. */
    }
  };

  return (
    <div className="flex items-stretch overflow-hidden rounded-2xl border border-line bg-ink-3">
      <pre className="artifact min-w-0 flex-1 overflow-x-auto px-4 py-3 text-bone">
        <code>{cmd}</code>
      </pre>
      <button
        type="button"
        onClick={copy}
        aria-label="Copy command"
        className="grid w-12 shrink-0 place-items-center border-l border-line text-mute transition-colors hover:text-neon"
      >
        {done ? <Check size={16} aria-hidden className="text-neon" /> : <Copy size={16} aria-hidden />}
      </button>
      <span className="sr-only" aria-live="polite">
        {done ? "Copied" : ""}
      </span>
    </div>
  );
}
