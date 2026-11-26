# State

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
