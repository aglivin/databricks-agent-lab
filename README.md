![databricks-agent-lab: build, test and deploy AI agents on Databricks](docs/assets/banner.svg)

# databricks-agent-lab

[![CI](https://github.com/aglivin/databricks-agent-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/aglivin/databricks-agent-lab/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-ffb85c)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-35122a)
![Databricks](https://img.shields.io/badge/Databricks-Agent%20Bricks-ff3621?logo=databricks&logoColor=white)

An agent can pick the right tool and still give the wrong answer, so this lab tests the business rule and the facts in each answer.

Code for the YouTube series on building, testing and deploying AI agents on Databricks. One numbered folder per video. All data is synthetic.

[Architecture](#architecture) · [Videos](#videos) · [Quick start](#quick-start) · [Repository layout](#repository-layout) · [What was run](#what-was-really-run) · [Known limits](#known-limits) · [Author](#author)

## Architecture

<p align="center"><a href="docs/diagrams/databricks.svg?raw=true"><img src="docs/diagrams/databricks.svg" width="480" alt="From GitHub to Databricks: laptop, Git folder, agent app, model serving and traces"></a></p>

Click the diagram to open it full size, then click a box to open its code or step.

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

## Databricks

The [step-by-step guide](01-build-test-deploy-agent/README.md) goes from this clone to a deployed agent. The Databricks project itself is not in this repository: `agentbricks init` creates it, and a small script adds the order tools.

## Repository layout

| Path | What is in it |
|---|---|
| [`01-build-test-deploy-agent/support_agent`](01-build-test-deploy-agent/support_agent) | Agent, tools, data and the fake model |
| [`01-build-test-deploy-agent/eval`](01-build-test-deploy-agent/eval) | 12 questions and the MLflow evaluation |
| [`01-build-test-deploy-agent/tests`](01-build-test-deploy-agent/tests) | Offline tests |
| [`01-build-test-deploy-agent/databricks-app`](01-build-test-deploy-agent/databricks-app) | Files and the script for the Databricks project |
| [`docs`](docs) | Banner, diagrams, their specs and tests |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | CI: ruff and pytest |

To rebuild the diagrams after a change in `docs/diagrams/specs`, run `python3 docs/diagrams/build.py`.

## What was really run

| Run | Result |
|---|---|
| Tests and both evaluations, offline with a fake model | `v1` fails, `v2` passes |
| 2027-01-01, `system.ai.gpt-oss-20b`, trial workspace | 12/12 right tool, 11/12 complete answers, 0 invented facts. The script for that run is not in this repository. |
| 2027-01-01, deploy in a trial workspace | Run once, 3 min 44 s |

## Known limits

- The tests and the evaluation use a deterministic fake instead of a language model. They check the tools, the rule and the agent's control flow, not the quality of a real model.
- The fake picks a tool by English keywords and an order number like `A-1002`. It does not understand other wording, other languages or a second order in the same question.
- The tools take an order number and do not check who is asking. Add authorisation before you use real data.
- Deploy was run once, on 2027-01-01, in a trial workspace. Traces of the deployed app could not be opened (404). Local traces work.
- The clean-up commands have not been run.
- The Agent Bricks CLI is in Beta, so commands can change.

## Author

Andrei Glivinschi

- Website: [orbitaldatacrew.com](https://orbitaldatacrew.com). Need help with Databricks or AI agents? Start there.
- LinkedIn: [andrei-glivinschi](https://www.linkedin.com/in/andrei-glivinschi/)

## Licence

[MIT](LICENSE), author Andrei Glivinschi.
