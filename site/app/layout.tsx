import type { Metadata, Viewport } from "next";
import { JetBrains_Mono, Space_Grotesk } from "next/font/google";
import { LenisProvider } from "@/components/lenis-provider";
import { GOATCOUNTER, GOATCOUNTER_SCRIPT, SITE_URL } from "@/lib/site";
import "./globals.css";

const space = Space_Grotesk({ subsets: ["latin"], variable: "--font-space", display: "swap" });
const jetbrains = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: "ForgeAI: an agent factory that doesn't trust its own model",
  description:
    "Brief and documents in, tested agent out. Every model claim passes a deterministic check. Two demo runs on a 4B local model, with every artifact committed.",
  openGraph: {
    title: "ForgeAI",
    description: "An agent factory where the code overrules the model. Every number on this page comes from a committed run file.",
    url: SITE_URL,
    type: "website",
  },
};

export const viewport: Viewport = { themeColor: "#0a0a0b", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${space.variable} ${jetbrains.variable}`}>
      <body className="min-h-dvh">
        <a
          href="#main"
          className="label fixed left-4 top-4 z-[60] -translate-y-24 rounded-full bg-neon px-4 py-2 text-ink focus:translate-y-0"
        >
          Skip to content
        </a>
        {/* Static grain, painted once (house style: never animated). */}
        <div aria-hidden className="grain pointer-events-none fixed inset-0 z-50 opacity-[0.07] mix-blend-overlay" />
        <LenisProvider>{children}</LenisProvider>
        {/* Cookie-free page and video-play counts. Absent until a GoatCounter code is set. */}
        {GOATCOUNTER && (
          <script
            async
            src={GOATCOUNTER_SCRIPT.src}
            integrity={GOATCOUNTER_SCRIPT.integrity}
            crossOrigin="anonymous"
            data-goatcounter={`https://${GOATCOUNTER}.goatcounter.com/count`}
          />
        )}
      </body>
    </html>
  );
}
