import json
import re

import evaluate
import pytest
from support_agent.agent import Agent


def test_question_set_has_twelve_cases():
    rows = json.loads(evaluate.QUESTIONS.read_text())
    assert len(rows) == 12
    assert all(row["expectations"]["facts"] for row in rows)


@pytest.mark.parametrize(("rule", "passes"), [("v1", False), ("v2", True)])
def test_evaluation_fails_the_first_rule_and_passes_the_fix(rule, passes, tmp_path):
    result = evaluate.run(rule, tmp_path)
    assert evaluate.passed(result) is passes
    assert result.metrics["correct_tool/mean"] == 1.0
    assert bool(evaluate.failures(result)) is not passes


@pytest.mark.parametrize(
    "broken", [["my order A-1001"], ["A-1004"], [""]], ids=["first", "later", "all"]
)
def test_a_crashing_agent_fails_with_a_list(broken, tmp_path, monkeypatch):
    class Crashing(Agent):
        def ask(self, question):
            if any(part in question for part in broken):
                raise RuntimeError("boom")
            return super().ask(question)

    monkeypatch.setattr(evaluate, "Agent", Crashing)
    result = evaluate.run("v2", tmp_path)
    crashed = 12 if broken == [""] else 1
    report = evaluate.failures(result)
    assert evaluate.passed(result) is False
    assert len(report) == crashed
    assert all("the agent crashed: RuntimeError('boom')" in block for block in report)
    assert result.metrics["expected_facts/mean"] == pytest.approx((12 - crashed) / 12)


def test_an_answer_about_another_order_fails(tmp_path, monkeypatch):
    class WrongOrder(Agent):
        def ask(self, question):
            reply = super().ask(question)
            return reply._replace(answer=re.sub(r"Order A-\d+", "Order A-0000", reply.answer))

    monkeypatch.setattr(evaluate, "Agent", WrongOrder)
    assert len(evaluate.failures(evaluate.run("v2", tmp_path))) == 9


@pytest.mark.parametrize(("rule", "code"), [("v1", 1), ("v2", 0)])
def test_main_exit_code(rule, code, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "HERE", tmp_path / "repo" / "eval")
    monkeypatch.setattr("sys.argv", ["evaluate.py", "--rule", rule])
    assert evaluate.main() == code


def test_failure_report_shows_question_expected_and_answer(tmp_path):
    report = "\n".join(evaluate.failures(evaluate.run("v1", tmp_path)))
    assert "Q:        Can I return order A-1003?" in report
    assert "expected: Order A-1003, is eligible, 2027-01-15" in report
    assert "answer:   Order A-1003 is not eligible" in report


EXPECTED = {"tool": "return_eligibility", "facts": ["is eligible", "2027-02-04"]}
EXPECTED["never"] = ["not eligible"]
GOOD = "Order A-1002 is eligible for return until 2027-02-04."


@pytest.mark.parametrize(
    ("tool", "answer", "tool_ok", "facts_ok"),
    [
        ("return_eligibility", GOOD, True, True),
        ("order_status", GOOD, False, True),
        ("return_eligibility", "Order A-1002 is eligible for return.", True, False),
        ("return_eligibility", f"{GOOD} It is not eligible.", True, False),
    ],
)
def test_scorers(tool, answer, tool_ok, facts_ok):
    outputs = {"tool": tool, "answer": answer}
    assert evaluate.correct_tool(outputs=outputs, expectations=EXPECTED) is tool_ok
    assert evaluate.expected_facts(outputs=outputs, expectations=EXPECTED) is facts_ok
