# databricks-agent-lab

Code for the YouTube series on building, testing and deploying AI agents on Databricks. One numbered folder per video. All data is synthetic.

## Videos

| Video | Folder | What you learn |
|---|---|---|
| Build, test and deploy an AI agent on Databricks (link coming soon) | [`01-build-test-deploy-agent`](01-build-test-deploy-agent) | Tools with a clear business rule, offline tests, evaluation with MLflow, deploy with the Agent Bricks CLI |

## Quick start

You need [`uv`](https://docs.astral.sh/uv/). No Databricks workspace, no API key.

```sh
uv sync
uv run pytest -q
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v1
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v2
```

The `v1` command is meant to fail (exit code 1). The `v2` command passes.

## Known limits

- The tests and the evaluation use a deterministic fake instead of a language model. They check the tools, the rule and the agent's control flow, not the quality of a real model.
- The fake picks a tool by English keywords and an order number like `A-1002`. It does not understand other wording, other languages or a second order in the same question.
- The tools take an order number and do not check who is asking. Add authorisation before you use real data.
- The deploy steps have not been run against a workspace yet.
- The Agent Bricks CLI is in Beta, so commands can change.

## Contact

Need help with Databricks or AI agents? [orbitaldatacrew.com](https://orbitaldatacrew.com)

## Licence

[MIT](LICENSE), author aglivin.
