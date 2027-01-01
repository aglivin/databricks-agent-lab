import pytest
from agent.agent import SYSTEM_PROMPT
from agent.tools import all_tools


def call(name, order_id):
    tools = {tool.name: tool for tool in all_tools()}
    return tools[name].invoke({"order_id": order_id})


def test_only_the_order_tools_are_registered():
    assert {tool.name for tool in all_tools()} == {"get_order_status", "check_return_eligibility"}


@pytest.mark.parametrize("tool", all_tools(), ids=lambda tool: tool.name)
def test_model_sees_only_the_order_number(tool):
    assert set(tool.args) == {"order_id"}


def test_return_window_counts_from_delivery():
    assert call("check_return_eligibility", "A-1003") == {
        "order_id": "A-1003",
        "eligible": True,
        "last_day": "2027-01-15",
    }


def test_unknown_order_has_no_data():
    assert call("get_order_status", "A-9999") is None


def test_prompt_has_the_no_data_answer():
    assert "I have no data" in SYSTEM_PROMPT
