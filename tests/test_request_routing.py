from forgeai.agent import Agent, request_prompt


def test_unavailable_weather_does_not_query_previous_catalogue_item():
    agent = Agent.__new__(Agent)
    agent.tools = {"csv_lookup": object(), "calculator": object(), "current_date": object()}
    reply = agent.answer("What will the weather be at the Singapore yard tomorrow?",
                         [("What is the price of DK-7102?", "USD 388.")])
    assert reply["refused"] and not reply["tool_calls"] and not reply["retrieved"]


def test_unspecified_quote_requests_both_inputs_before_lookup():
    agent = Agent.__new__(Agent)
    agent.tools = {"csv_lookup": object(), "calculator": object()}
    reply = agent.answer("the total cost of some quantity of a catalogued part")
    assert reply["needs_clarification"] and not reply["refused"] and not reply["tool_calls"]
    assert "part number" in reply["answer"] and "how many" in reply["answer"]
    assert "how many" not in agent.answer("Quote for 6 units of a catalogued item.")["answer"]


def test_supported_or_documentary_questions_continue_to_the_normal_runner():
    tools = {"csv_lookup": None, "calculator": None}
    assert request_prompt("What is the total cost of 6 units of PP-4101?", tools) is None
    assert request_prompt("What is the total cost of a part called a ballast pump seal?", tools) is None
    assert request_prompt("How do I calculate the total cost of a part?", tools) is None
    assert request_prompt("What is the weather policy for a delayed shipment?", tools) is None
    assert request_prompt("What is the weather in Singapore tomorrow?", {"weather": None}) is None
