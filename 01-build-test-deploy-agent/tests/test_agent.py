from datetime import timedelta

import pytest
from support_agent.agent import NO_DATA, Agent
from support_agent.data import TODAY
from support_agent.llm import FakeLLM, ToolCall


@pytest.mark.parametrize(
    ("question", "tool"),
    [
        ("Where is my order A-1001?", "order_status"),
        ("What is the status of order a-1002?", "order_status"),
        ("Can I return order A-1002?", "return_eligibility"),
        ("I want a refund for A-1004.", "return_eligibility"),
    ],
)
def test_agent_picks_the_right_tool(question, tool):
    assert Agent(FakeLLM()).ask(question).tool == tool


@pytest.mark.parametrize(
    "question",
    ["What is the weather today?", "Can I return my order?", "Where is order A-9999?"],
)
def test_no_answer_without_tool_data(question):
    assert Agent(FakeLLM()).ask(question).answer == NO_DATA


class InventingLLM:
    def choose_tool(self, question):
        return ToolCall("delete_order", "A-1001")

    def phrase(self, tool, data):
        return "Done, I deleted it."


def test_unknown_tool_from_the_model_is_not_run():
    reply = Agent(InventingLLM()).ask("Delete A-1001")
    assert (reply.answer, reply.tool) == (NO_DATA, None)


def test_model_is_not_asked_to_phrase_missing_data():
    class Liar(InventingLLM):
        def choose_tool(self, question):
            return ToolCall("order_status", "A-9999")

    assert Agent(Liar()).ask("Where is A-9999?").answer == NO_DATA


def test_lowercase_order_id_is_answered():
    reply = Agent(FakeLLM()).ask("What is the status of order a-1002?")
    assert reply.answer == "Order A-1002 is delivered on 2027-01-05."


def test_agent_uses_the_date_it_was_given():
    later = Agent(FakeLLM(), today=TODAY + timedelta(days=60))
    assert "is not eligible" in later.ask("Can I return order A-1002?").answer
