from forgeai.textutil import contains_fact, numbers, quote_in, unsupported_numbers


def test_numbers_normalise_indian_and_western_grouping():
    assert {"150000", "15000"} <= numbers("limit of INR 1,50,000 and INR 15,000")
    assert "412.5" in numbers("USD 412.50")
    assert "26" in numbers("26 weeks") and "5" in numbers("five days")


def test_contains_fact_is_strict_on_numbers():
    ans = "You get 24 working days of paid annual leave each year."
    assert contains_fact(ans, "24 working days of annual leave")
    assert not contains_fact(ans, "25 working days of annual leave")


def test_contains_fact_tolerates_reordering_but_not_synonyms():
    ans = "For expenses above INR 500 a receipt is required, except the daily allowance."
    assert contains_fact(ans, "receipts required above INR 500")
    assert not contains_fact(ans, "receipts required above INR 1000")
    # Synonym paraphrase is deliberately NOT accepted here; the judge's LLM fact-check handles it.
    assert not contains_fact("Receipts are needed for anything over INR 500.", "receipts required above INR 500")


def test_contains_fact_binds_number_to_its_words():
    # Judge canary that fooled the bag-of-words matcher: the right number appears, but elsewhere.
    ans = ("Up to 11 days of unused annual leave may be carried over. "
           "Unused leave beyond the 5-day carry-over limit lapses on 31 March.")
    assert not contains_fact(ans, "5 days of unused annual leave")
    assert contains_fact("You get 24 working days. That is paid annual leave.", "24 working days of annual leave")


def test_dollar_sign_and_csv_style_facts_match():
    ans = "The unit price is $388.00 and the lead time is 7 days, according to spares_catalogue.csv."
    assert contains_fact(ans, "unit_price_usd: 388.00")
    assert not contains_fact(ans, "unit_price_usd: 398.00")


def test_rate_words_match_their_per_unit_forms():
    ans = "For Tier 2 cities the daily allowance for meals and incidentals is INR 1,800."
    assert contains_fact(ans, "INR 1,800 per day")
    assert not contains_fact(ans, "INR 1,900 per day")
    assert contains_fact("Internet is reimbursed up to INR 1,000 monthly.", "INR 1,000 per month")


def test_derived_numbers_from_question_values_are_not_hallucinations():
    ev = "Annual leave accrues at the rate of 2 days for each completed month of service."
    assert unsupported_numbers("After 9 months you have accrued 18 days.", ev, derive_from={"9"}) == set()
    assert unsupported_numbers("After 9 months you have accrued 20 days.", ev, derive_from={"9"}) == {"20"}


def test_contains_fact_without_numbers_needs_most_words():
    assert contains_fact("Cash and vouchers must never be accepted.", "never accept cash")
    assert not contains_fact("Gifts below the limit are fine.", "never accept cash vouchers")


def test_quote_in_rejects_fabricated_quotes():
    src = "Employees receive 12 days of paid sick leave per leave year."
    assert quote_in("Employees receive 12 days of paid sick leave", src)
    assert not quote_in("Employees receive 15 days of paid sick leave", src)
    assert not quote_in("salary is credited on the last working day", src)


def test_unsupported_numbers_flags_invented_figures():
    ev = "Hotel cap Tier 1 INR 9,000 per night; Tier 2 INR 6,000."
    assert unsupported_numbers("Tier 2 cap is INR 6,000 per night.", ev) == set()
    assert unsupported_numbers("Tier 2 cap is INR 7,500 per night.", ev) == {"7500"}
