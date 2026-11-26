from forgeai.llm import clean


def test_clean_cuts_json_debris_after_curly_quote():
    assert clean("Leave request process”, 1, 2, 3], 13,") == "Leave request process"
    assert clean("all departments.”}, 1], 2{") == "all departments."
    assert clean({"a": ["x”} 5]}] } 2024-05-03"]}) == {"a": ["x"]}


def test_clean_keeps_legit_curly_quotes_as_ascii():
    assert clean("the “Anchor” portal, then HR") == 'the "Anchor" portal, then HR'
    assert clean("‘shore staff’ means") == "'shore staff' means"
