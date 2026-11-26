import json
from pathlib import Path

from forgeai.cli import _scripted

ANSWERS = json.loads((Path(__file__).resolve().parents[1] / "demos" / "procurement" / "answers.json").read_text())

# The five questions gemma3 actually asked in a procurement run (trimmed).
QS = [
    "Could you please elaborate on the 'Technical Superintendents' - are these primarily focused on engine maintenance?",
    "Regarding the comparison of supplier terms, is there a specific priority or weighting system we should use?",
    "When the assistant encounters information not explicitly covered in the provided documents, how should it respond?",
    "To what extent should the assistant adopt a formal or informal tone when communicating with the superintendants?",
    "Can you define what constitutes a 'good answer'? Should it offer contextual insights or next steps?",
]


def test_scripted_requester_matches_each_question_to_the_right_answer():
    ask = _scripted(ANSWERS)
    got = [ask(q, "default") for q in QS]
    assert got[0].startswith("Technical superintendents")
    assert got[1].startswith("Show the two approved suppliers")
    assert got[2].startswith("Say plainly that the documents do not cover it")
    assert got[3].startswith("Short and factual")
    assert got[4].startswith("The requested figure")
    assert len(set(got)) == 5  # no answer reused
    assert ask.scripted


def test_scripted_requester_handles_the_second_run_questions():
    ask = _scripted(ANSWERS)
    q_part = ("The brief states the assistant must 'never guess a part number'. How should it handle a part "
              "number that is not found in the catalogue?")
    q_cost = ("When estimating total order costs, including urgent surcharges, what level of granularity do "
              "you require? Should it include freight, insurance and customs duties?")
    assert ask(q_part, "d").startswith("Say the part number is not in the catalogue")
    assert ask(q_cost, "d").startswith("Catalogue unit price times quantity")


def test_scripted_requester_falls_back_to_default_when_nothing_matches():
    ask = _scripted(ANSWERS)
    assert ask("Which colour should the logo be?", "blue") == ""
