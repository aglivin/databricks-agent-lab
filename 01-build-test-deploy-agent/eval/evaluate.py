import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
from mlflow.genai.scorers import scorer
from mlflow.models.evaluation import EvaluationResult

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from support_agent.agent import Agent  # noqa: E402
from support_agent.llm import FakeLLM  # noqa: E402
from support_agent.tools import return_eligibility, return_eligibility_v1  # noqa: E402

QUESTIONS = HERE / "questions.json"
RULES = {"v1": return_eligibility_v1, "v2": return_eligibility}


@scorer
def correct_tool(outputs: dict, expectations: dict) -> bool:
    return (outputs["tool"] or "none") == expectations["tool"]


@scorer
def expected_facts(outputs: dict, expectations: dict) -> bool:
    answer = outputs["answer"]
    stated = all(fact in answer for fact in expectations["facts"])
    return stated and not any(claim in answer for claim in expectations["never"])


def answer(agent: Agent, question: str) -> dict:
    try:
        return agent.ask(question)._asdict()
    except Exception as error:
        return {"answer": f"the agent crashed: {error!r}", "tool": "crashed"}


def run(rule: str, store: Path) -> EvaluationResult:
    store = store.resolve()
    store.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{store / 'mlflow.db'}")
    name = "order-support-agent"
    if mlflow.get_experiment_by_name(name) is None:
        mlflow.create_experiment(name, artifact_location=(store / "artifacts").as_uri())
    mlflow.set_experiment(name)
    agent = Agent(FakeLLM(), eligibility=RULES[rule])
    with mlflow.start_run(run_name=f"rule-{rule}"):
        result = mlflow.genai.evaluate(
            data=json.loads(QUESTIONS.read_text()),
            predict_fn=lambda question: answer(agent, question),
            scorers=[correct_tool, expected_facts],
        )
    return result


def failures(result: EvaluationResult) -> list[str]:
    report = []
    for _, row in result.result_df.iterrows():
        if row.get("correct_tool/value") == True and row.get("expected_facts/value") == True:  # noqa: E712
            continue
        reply = row["response"]
        answer = (
            f"{reply['answer']} [tool: {reply['tool']}]" if reply else "none, the agent crashed"
        )
        report.append(
            f"Q:        {row['request']['question']}\n"
            f"expected: {', '.join(row['facts/value'])}\n"
            f"answer:   {answer}"
        )
    return report


def passed(result: EvaluationResult) -> bool:
    complete = len(result.result_df) == len(json.loads(QUESTIONS.read_text()))
    crashed = result.metrics.get("predict_error_count", 0)
    return complete and not crashed and not failures(result)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rule", choices=RULES, default="v2")
    rule = parser.parse_args().rule
    result = run(rule, HERE.parents[1] / ".mlflow")
    for block in failures(result):
        print(f"\n{block}")
    print()
    for name, value in sorted(result.metrics.items()):
        print(f"{name}: {value:.3f}")
    print(f"rule {rule}: {'PASS' if passed(result) else 'FAIL'}")
    return 0 if passed(result) else 1


if __name__ == "__main__":
    sys.exit(main())
