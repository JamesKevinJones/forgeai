"""Verify both shipped agent definitions and recompute recorded pass totals offline."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def audit(folder):
    expected = read(folder / "evalset.json")["cases"]
    actual = read(folder / "final_results.json")
    ids = [c["id"] for c in expected]
    check(len(ids) >= 20 and len(set(ids)) == len(ids), "Missing or duplicate evaluation cases")
    def identity(rows):
        return [(r["id"], r["split"], r["question"]) for r in rows]
    check(identity(actual) == identity(expected), "Results do not match frozen questions and splits")
    selected = read(folder / "run_meta.json")["final_iteration"]
    agent = read(folder / "agent.json")
    check(agent == read(folder / "iterations" / f"iter{selected}_agent.json"), "Selected agent mismatch")
    check(actual == read(folder / "iterations" / f"iter{selected}_results.json"), "Selected results mismatch")
    for file in agent["knowledge"]["files"]:
        check((folder / agent["knowledge"]["docs_dir"] / file).is_file(), f"Missing source file {file}")
    cards = read(folder / "scorecard.json")
    check(len(cards) <= 4, "Exceeded three critic iterations")
    for card in cards:
        index = card["iteration"]
        path = folder / "iterations" / f"iter{index}_results.json"
        if not path.exists():
            # The factory records a no-op critic iteration in the scorecard only.
            check(not card["kept"] and index > 0, "Missing scored candidate results")
            previous = next(c for c in reversed(cards[:cards.index(card)]) if c["kept"])
            for key in ("passed","n","dev_pass_rate","holdout_pass_rate"):
                check(card[key] == previous[key], "No-op critic score differs from its parent")
            continue
        rows = read(path)
        check(identity(rows) == identity(expected), f"Iteration {index} changed the case set")
        scored = [r for r in rows if not r.get("infra_error")]
        check(sum(r["passed"] for r in scored) == card["passed"] and len(scored) == card["n"], "Incorrect total")
        for split in ("dev","holdout"):
            subset = [r for r in scored if r["split"] == split]
            rate = round(sum(r["passed"] for r in subset)/len(subset), 3)
            check(rate == card[split+"_pass_rate"], f"Incorrect {split} rate")
    valid = [r for r in actual if not r.get("infra_error")]
    held = [r for r in valid if r["split"] == "holdout"]
    print(f"{folder.name}: {sum(r['passed'] for r in valid)}/{len(valid)}; "
          f"held-out {sum(r['passed'] for r in held)}/{len(held)}; selected iteration {selected}")


if __name__ == "__main__":
    for name in ("hr","procurement"):
        audit(ROOT / "runs" / name)
