import { GithubMark } from "@/components/brand-icons";
import { REPO } from "@/lib/site";

const LINKS = [
  ["#demo", "Demo"],
  ["#stages", "Pipeline"],
  ["#results", "Results"],
  ["#evals", "Evals"],
  ["#run", "Run it"],
] as const;

export function SiteHeader() {
  return (
    <header className="header-scrim fixed inset-x-0 top-0 z-40">
      <nav aria-label="Primary" className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        <a href="#top" className="font-display text-lg font-semibold tracking-tight text-bone">
          Forge<span className="text-neon">AI</span>
        </a>
        <ul className="hidden items-center gap-7 md:flex">
          {LINKS.map(([href, label]) => (
            <li key={href}>
              <a href={href} className="text-sm text-mute transition-colors hover:text-bone">
                {label}
              </a>
            </li>
          ))}
        </ul>
        <a
          href={REPO}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line px-4 text-sm text-bone transition-colors hover:border-neon hover:text-neon"
        >
          <GithubMark size={15} />
          <span>Source</span>
        </a>
      </nav>
    </header>
  );
}
