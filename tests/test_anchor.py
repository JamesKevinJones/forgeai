from pathlib import Path

from forgeai.guard import resolve_twins
from forgeai.textutil import anchor_coverage


def _r(topic, ok):
    return {"topic": topic, "supported": ok, "verdict": "", "doc": "d.pdf" if ok else "", "quote": "q" if ok else ""}


def test_resolve_twins_rescues_reworded_topic_but_not_real_gap():
    rs = [_r("hybrid working", True), _r("Hybrid working setup", False), _r("Salary credit dates", False)]
    resolve_twins(rs, corpus_prefixes={"hybr", "work", "setu", "date", "sala"})
    assert rs[1]["supported"] and "resolved" in rs[1]["verdict"]
    assert not rs[2]["supported"]


def test_tool_and_umbrella_rescues_do_not_touch_real_gaps():
    from forgeai.guard import rescue_computed_and_umbrella
    proc = [_r("spares catalogue", True), _r("Part number availability", True), _r("stock", False),
            _r("total order cost", False), _r("expected delivery dates", False),
            _r("ship spare-parts procurement", False)]
    corpus = {"spar", "part", "stoc", "orde", "deli", "lead", "time", "tota", "valu", "date"}
    rescue_computed_and_umbrella(proc, corpus, ["csv_lookup", "calculator", "current_date"])
    assert all(r["supported"] for r in proc), [r["topic"] for r in proc if not r["supported"]]
    hr = [_r("leave", True), _r("travel and expense claims", True), _r("salary credit date", False),
          _r("Monthly salary credit dates", False), _r("income-tax declaration", False)]
    rescue_computed_and_umbrella(hr, {"leav", "trav", "expe", "sala", "mont", "date", "tax", "decl"}, [])
    assert [r["supported"] for r in hr] == [True, True, False, False, False]


def test_filler_words_do_not_raise_the_bar():
    assert anchor_coverage("Hybrid working arrangements", REMOTE)[0] == 1.0

SYN = Path(__file__).resolve().parents[1] / "demos" / "_synthesis" / "hr"
TRAVEL = (SYN / "travel_expense_policy.md").read_text(encoding="utf-8")
REMOTE = (SYN / "remote_work_and_conduct.md").read_text(encoding="utf-8")
PAYROLL = "Claims are reimbursed with the next monthly payroll cycle after approval by the reporting manager and Finance."
TAXLINE = "Working outside India for more than 10 working days in a calendar year needs approval from the Head of HR, because of tax and data-protection rules."


def test_unrelated_real_sentences_do_not_anchor_gap_topics():
    assert anchor_coverage("salary credit date", PAYROLL)[0] < 0.5
    assert anchor_coverage("Monthly salary credit dates", PAYROLL)[0] < 0.5
    assert anchor_coverage("income-tax declaration", TAXLINE)[0] < 0.5
    assert anchor_coverage("Income-tax declaration assistance", TAXLINE)[0] < 0.5


def test_real_topics_anchor_despite_wording_differences():
    assert anchor_coverage("hybrid working", REMOTE)[0] >= 0.5
    assert anchor_coverage("travel and expense claims", TRAVEL)[0] >= 0.5
    assert anchor_coverage("Remote work eligibility", REMOTE)[0] >= 0.5
    assert anchor_coverage("HR policy questions", REMOTE)[0] >= 0.5
