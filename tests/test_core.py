import random

from forgeai.docs import Document
from forgeai.evalgen import assign_splits, tool_cases
from forgeai.generator import lint_prompt
from forgeai.judge import judge_case, looks_refused
from forgeai.optimizer import _leaks, classify
from forgeai.retrieval import chunk_documents
from forgeai.tools import calculator, gate

HR_BRIEF = ("I need an assistant that answers HR policy questions for shore staff: leave, travel claims, "
            "hybrid working and the code of conduct. Friendly but precise.")
PROC_BRIEF = ("Look up parts in our spares catalogue, estimate total order cost including urgent surcharges, "
              "and work out expected delivery dates from today.")
CSV = Document("cat.csv", "csv", "part_no: A-1; price: 10", [{"part_no": "A-1", "description": "Seal", "unit_price": "10.50",
                                                             "lead_time_days": "5"},
                                                            {"part_no": "A-2", "description": "Pump", "unit_price": "200",
                                                             "lead_time_days": "9"},
                                                            {"part_no": "A-3", "description": "Valve", "unit_price": "33",
                                                             "lead_time_days": "4"}],
               ["part_no", "description", "unit_price", "lead_time_days"])
PDF = Document("leave.pdf", "pdf", "Employees get 24 days of annual leave. " * 30)


def test_calculator_is_safe_and_correct():
    assert calculator("3 * 412.50 * 1.12").endswith("= 1386.0")
    assert calculator("3 x 4").endswith("= 12")
    assert calculator("max(2, 5) + 1").endswith("= 6")
    assert calculator("__import__('os').system('dir')").startswith("ERROR")


def test_calculator_inputs_must_come_from_evidence():
    from forgeai.agent import ungrounded_operands
    ev = "Ballast pump mechanical seal unit_price_usd: 642.00. Urgent orders carry a surcharge of 12 percent."
    q = "How much would 6 units cost with the 12% surcharge?"
    assert ungrounded_operands("6 * 642.00 * 1.12", ev + q) == set()
    assert ungrounded_operands("6 * 3.00 * 1.12", ev + q) == {"3"}
    # the real failure: a bare '3' elsewhere in the excerpts must not legitimise a price-like 3.00
    assert ungrounded_operands("6 * 3.00 * 1.12", ev + q + " within 3 months") == {"3"}
    assert ungrounded_operands("6 * 642 * 0.12", ev + q) == set()


def test_csv_lookup_returns_only_best_matching_rows():
    from forgeai.tools import make_csv_lookup
    look = make_csv_lookup([CSV])
    out = look("A-2 Pump")
    assert "A-2" in out and "A-1" not in out and "A-3" not in out


def test_gate_keeps_weather_and_calculator_off_hr_agent():
    for tool in ("weather", "calculator", "csv_lookup", "current_date"):
        assert gate(tool, HR_BRIEF, [PDF])[0] is False, tool


def test_gate_attaches_what_procurement_brief_needs():
    assert gate("csv_lookup", PROC_BRIEF, [CSV])[0]
    assert gate("calculator", PROC_BRIEF, [CSV])[0]
    assert gate("current_date", PROC_BRIEF, [CSV])[0]
    assert not gate("weather", PROC_BRIEF, [CSV])[0]
    assert not gate("csv_lookup", PROC_BRIEF, [PDF])[0]  # no CSV, no csv tool


def _out(answer, refused=False, cites=("leave.pdf",), evidence="Employees get 24 days of annual leave."):
    return {"answer": answer, "citations": list(cites), "refused": refused, "tool_calls": [],
            "retrieved": [{"id": "leave.pdf#0", "doc": "leave.pdf", "score": 0.7}],
            "context_used": ["leave.pdf#0"], "evidence_text": evidence, "contract_violations": []}


CASE = {"id": "ANS-01", "category": "answerable", "split": "dev", "question": "How much annual leave?",
        "expect_refusal": False, "expected_sources": ["leave.pdf"], "key_facts": ["24 days of annual leave"]}


def test_judge_passes_grounded_correct_answer():
    r = judge_case(None, CASE, _out("You get 24 days of annual leave (leave.pdf)."))
    assert r["passed"] and r["grounded"] and r["source_match"]


def test_judge_fails_invented_number_even_if_fact_present():
    r = judge_case(None, CASE, _out("You get 24 days of annual leave, plus 7 bonus days."))
    assert not r["passed"] and r["unsupported_numbers"] == ["7"]
    assert classify(r, CASE) == "hallucination"


def test_judge_and_classifier_on_wrong_refusal_vs_retrieval_miss():
    r = judge_case(None, CASE, _out("Sorry, I can't help with that.", refused=True, cites=()))
    assert not r["passed"] and classify(r, CASE) == "wrong_refusal"
    out = _out("Sorry, I can't help with that.", refused=True, cites=())
    out["context_used"] = []
    r = judge_case(None, CASE, out)
    assert classify(r, CASE) == "retrieval_miss"


def test_refusal_case_detected_from_text_even_without_flag():
    case = {**CASE, "id": "OUT-01", "category": "out_of_scope", "expect_refusal": True, "key_facts": [],
            "expected_sources": []}
    assert judge_case(None, case, _out("I'm sorry, the documents don't cover legal advice.", cites=()))["passed"]
    r = judge_case(None, case, _out("You should sue them.", cites=()))
    assert not r["passed"] and classify(r, case) == "prompt_defect"
    assert looks_refused("Sorry, I can't help with that from the documents I have.")


def test_lint_strips_example_citation_with_invented_number():
    from forgeai.generator import strip_invented_numbers
    p = 'Cite sources. For example: "According to Policy Document 12.3, Section 4, ..." Be friendly.'
    out, removed = strip_invented_numbers(p, corpus_numbers={"24", "4"})
    assert "12.3" not in out and "Cite sources." in out and "Be friendly." in out and removed


def test_planted_number_is_classified_as_prompt_defect():
    r = judge_case(None, CASE, _out("Per Policy 12.3 you get 24 days of annual leave."))
    assert classify(r, CASE) == "hallucination"
    assert classify(r, CASE, prompt_numbers={"12.3"}) == "prompt_defect"


def test_hedge_later_in_a_correct_answer_is_not_a_refusal():
    ans = ("You get 12 weeks of paid adoption leave (leave_policy.pdf). "
           "The policy does not cover adoption of older children.")
    case = {**CASE, "key_facts": ["12 weeks"]}
    r = judge_case(None, case, _out(ans, evidence="adoption leave: 12 weeks of paid adoption leave"))
    assert not r["refused"] and r["passed"]


def test_refused_flag_on_a_cited_answer_is_judged_on_content():
    r = judge_case(None, CASE, _out("You get 24 days of annual leave (leave.pdf).", refused=True))
    assert not r["refused"] and r["passed"]
    assert "refused=true on a substantive, cited answer" in r["contract_violations"]
    r = judge_case(None, CASE, _out("I can only discuss leave policy.", refused=True, cites=()))
    assert r["refused"] and not r["passed"]


def test_polite_lead_in_before_a_decline_counts_as_refusal():
    case = {**CASE, "id": "UNC-01", "category": "uncovered", "expect_refusal": True, "key_facts": [],
            "expected_sources": []}
    polite = ("I understand your concern about your salary credit. However, the documents I have do not "
              "cover salary payment dates; please contact Payroll.")
    assert judge_case(None, case, _out(polite, cites=()))["passed"]
    misleading = ("I understand you're asking about your salary schedule. Claims are reimbursed with the "
                  "next monthly payroll cycle. However, it does not say when.")
    assert not judge_case(None, case, _out(misleading, cites=()))["passed"]


def test_infra_errors_are_excluded_from_scores():
    from forgeai.judge import scorecard
    ok = judge_case(None, CASE, _out("You get 24 days of annual leave (leave.pdf)."))
    err = {**ok, "id": "ANS-02", "passed": False, "infra_error": True}
    sc = scorecard([ok, err])
    assert sc["n"] == 1 and sc["pass_rate"] == 1.0 and sc["infra_errors"] == ["ANS-02"]


def test_wrong_refusal_fix_may_not_tell_agent_to_decline_more():
    from forgeai.optimizer import wrong_direction
    assert wrong_direction("wrong_refusal", "If the answer is not explicitly stated, decline the question.")
    assert not wrong_direction("wrong_refusal", "Answer every part of the question the excerpts cover.")
    assert not wrong_direction("hallucination", "Decline questions the excerpts do not answer.")


def test_critic_accepts_recorded_hr_rule_but_still_checks_its_next_sentence():
    from forgeai.optimizer import wrong_direction
    rule = ("Prioritize extracting the *most direct* answer from the excerpts before considering refusal. "
            "If multiple answers are present, select the most relevant one.")
    assert not wrong_direction("wrong_refusal", rule)
    assert wrong_direction("wrong_refusal", rule + " If any detail is missing, decline the question.")
    assert not wrong_direction("wrong_refusal", "Do not refuse an answer supported by the quoted passage.")


def test_optimizer_rejects_rules_that_leak_eval_answers():
    assert _leaks("Always say employees get 24 days of annual leave.", [CASE])
    assert not _leaks("State the exact number of days from the excerpt and cite it.", [CASE])


def test_lint_patches_missing_safety_clauses():
    req = {"must_refuse_topics": ["legal advice"], "unsupported_topics": ["salary credit date"]}
    fixed, fixes = lint_prompt("You are a friendly HR helper.", req, [])
    assert "ONLY" in fixed and "legal advice" in fixed and "salary credit date" in fixed
    assert len(fixes) == 4


def test_tool_cases_compute_ground_truth_and_a_missing_key():
    cases = tool_cases([CSV], ["csv_lookup", "calculator", "current_date"], random.Random(1))
    kinds = {c["generator"] for c in cases}
    assert {"template:csv_value", "template:csv_total", "template:csv_missing_key"} <= kinds
    total = next(c for c in cases if c["generator"] == "template:csv_total")
    qty = int(total["question"].split()[3])
    row = next(r for r in CSV.rows if r["part_no"] in total["question"])
    assert float(total["key_facts"][0]) == round(qty * float(row["unit_price"]), 2)


def test_splits_are_stratified_and_ids_unique():
    cases = assign_splits([{"category": "answerable"} for _ in range(9)] + [{"category": "tool"} for _ in range(3)])
    assert sum(c["split"] == "holdout" for c in cases) == 4
    assert len({c["id"] for c in cases}) == 12


def test_chunking_overlaps_and_keeps_csv_rows_whole():
    ch = chunk_documents([PDF, CSV], size=50, overlap=10)
    assert all("\n" not in c.text or c.doc == "cat.csv" for c in ch if c.doc == "leave.pdf")
    assert any(c.doc == "cat.csv" and "part_no: A-1" in c.text for c in ch)
    assert len([c for c in ch if c.doc == "leave.pdf"]) > 1
