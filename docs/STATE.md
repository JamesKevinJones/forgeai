# State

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
1. Push to github.com/JamesKevinJones/forgeai (public, Kevin approved).
2. Deploy HF Space JamesKevinjones/forgeai from a `git archive` export (LF endings), with
   `deploy/hf-space/Dockerfile` and `README.md` at the Space root.
3. Kevin records the demo video from `docs/DEMO_SCRIPT.md` and fills the submission form.
4. Possible improvements: imperative-only direction check, a different-family judge model
   (`--judge-model qwen3:4b`), deterministic date-tool trigger, saving raw agent outputs so a
   run can be re-judged without re-running the agent.
