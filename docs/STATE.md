# State

## Showcase website, 26 November 2026

Codex's `codex/submission-review` branch was fast-forwarded into `main` (Kevin: "Merge as-is").
`site/` is a Next.js 16 static export in the Motion Kit look. At build time it reads `runs/`,
`baselines/` and `runs/hr_regression/`, so every number on it comes from a committed file.
`.github/workflows/pages.yml` builds it and publishes to https://jameskevinjones.github.io/forgeai/.
Local: `npm.cmd run dev` in `site/` serves http://localhost:3000/forgeai/.

Checked before the first deploy: the build and lint pass, the static HTML reads with JS off, there is
no horizontal scroll at 375px, all 632 text nodes pass 4.5:1 contrast, and the pinned walkthrough
holds at 1440x900. Reduced motion was not emulated: it is handled in code (no pin, no Lenis).

Open items found by hand on 26 Nov: the procurement prompt names a "Logistics Team" that no
document mentions (the linter checks numbers, not names). The quote routing in `agent.py`
(`request_prompt`) is narrow and was fitted to one demo question. Neither has a measured fix.

Video: Kevin chose Codex's 5:27 synthesised-narration walkthrough (`demo/forgeai-walkthrough.mp4`).
The README embeds it as a GitHub attachment (inline player); the website serves its own copy from
Pages (`site` prebuild copies it into `public/`, git-ignored there so it isn't committed twice).

## Analytics, 27 November 2026

The website counts page views and first video plays with GoatCounter (account
`forgeai-kevin`, dashboard https://forgeai-kevin.goatcounter.com, Kevin's login). Cookie-free,
aggregate only. The script is pinned to `count.v5.js` with an SRI hash in `site/lib/site.ts`;
setting `GOATCOUNTER` to "" removes it entirely. Repo views stay in GitHub Insights -> Traffic.

## Submitted, 26 November 2026

Kevin submitted the OceanAI assignment form with the repository link
https://github.com/JamesKevinJones/forgeai (public; its README carries the website, the video and
the evaluation PDF). Submitted state is commit `7e6b8ca` on `main`. Keep it reviewable until the
review is done: no history rewrites, no breaking changes to `runs/`, and the Pages site stays up.

Possible follow-ups, none started: make the prompt linter check names as well as numbers (the
"Logistics Team" contact), test calculator use on explicit subtotals, and replace the narrow quote
routing in `agent.py` with a measured fix from a fresh factory run.

## Local submission review, 26 November 2026

The `submission-review` branch builds on Claude's measured commit `506106d`. The final results audit reproduces HR 20/25 (holdout 5/8) and procurement 19/26 (holdout 6/8). The reviewer package contains `docs/evaluation.pdf`, the captioned 5:27 recording in `demo/forgeai-walkthrough.mp4`, and `scripts/verify_submission.py`.

Post-run changes protect existing scorecards, narrow the critic's rejection of useful rules, and handle direct unavailable forecasts and underspecified catalogue totals before tool lookup. The full Python suite passes 46 tests. The subsequent four-turn local smoke check passed three criteria. Its fourth answer computed 4 x USD 388 correctly, but omitted the calculator call. See `docs/review-smoke.json`.

Next engineering step: test calculator invocation on a fresh set of explicit catalogue subtotals, including fees, discounts and a missing quantity. Keep the recorded factory scores tied to their original run. Next submission step: Kevin reviews the local branch and publishes its media when ready.

_Last updated: 2026-11-26 20:00_

## Done
- Full pipeline, stages 1-8, in `src/forgeai/`; 41 unit tests on the deterministic core
  (`uv run pytest -q`).
- Final demo runs committed: `runs/hr` (20/25, held-out 62.5%), `runs/procurement` (19/26,
  held-out 75%), `runs/hr_regression` (regression mode on `demos/hr_v2`), and the hand-written
  baseline in `baselines/hr_handwritten` (22/25 on the factory's HR eval set).
- Streamlit UI (`app.py`), HF Docker Space files (`deploy/hf-space/`), demo video script
  (`docs/DEMO_SCRIPT.md`).
- Security review of the whole repo before first push: no findings at confidence >= 8.

## Known weak spots (also in README limitations)
- Half-refusals in HR ("I cannot answer..." followed by the right facts) count as failures.
- Follow-up questions ("6 of those") and the date tool are unreliable with gemma3:4b.
- Hand-testing found errors the generated eval sets missed (sick leave answered with annual-leave
  figures; wrong approver for a USD 30,000 order).
- The critic's direction check is a keyword match and rejected one good rule in the final HR run.

## Next step
1. DONE: pushed to https://github.com/JamesKevinJones/forgeai (public).
2. Hosting: HF Docker Spaces now need PRO, so the hosted UI goes on Streamlit Community Cloud
   (read-only, no model server). Kevin: share.streamlit.io, sign in with GitHub, Create app, repo
   JamesKevinJones/forgeai, branch main, file app.py, Python 3.12, Deploy. Then add the URL to
   README.md. Verified offline with Streamlit AppTest: all three runs render, 0 exceptions.
3. Kevin records the demo video from `docs/DEMO_SCRIPT.md` and fills the submission form.
4. Possible improvements: imperative-only direction check, a different-family judge model
   (`--judge-model qwen3:4b`), deterministic date-tool trigger, saving raw agent outputs so a
   run can be re-judged without re-running the agent.
