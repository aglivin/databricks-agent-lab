# 01: Build, test and deploy an AI agent on Databricks

A small order-support agent for a fictional shop. Video link: coming soon.

## Contents

- [How the agent works](#how-the-agent-works)
- [1. Clone from GitHub](#1-clone-from-github)
- [2. Install](#2-install)
- [3. Test](#3-test)
- [4. Evaluate version 1: it fails](#4-evaluate-version-1-it-fails)
- [5. Evaluate version 2: it passes](#5-evaluate-version-2-it-passes)
- [6. Open the repository in Databricks](#6-open-the-repository-in-databricks)
- [7. Create the Databricks project](#7-create-the-databricks-project)
- [8. Add the order agent](#8-add-the-order-agent)
- [9. Run the app locally](#9-run-the-app-locally)
- [10. Deploy](#10-deploy)
- [11. Traces](#11-traces)
- [12. Clean up](#12-clean-up)

## How the agent works

<p align="center"><a href="../docs/diagrams/agent.svg?raw=true"><img src="../docs/diagrams/agent.svg" width="480" alt="Inside the agent: question, agent, two tools, one return rule, order data, answer"></a></p>

| Part | File |
|---|---|
| Synthetic orders, fixed "today" 2027-01-15 | [`support_agent/data.py`](support_agent/data.py) |
| Tools: order status, return eligibility | [`support_agent/tools.py`](support_agent/tools.py) |
| Model interface and deterministic fake | [`support_agent/llm.py`](support_agent/llm.py) |
| Agent: answers only from tool data | [`support_agent/agent.py`](support_agent/agent.py) |
| 12 questions with expected facts | [`eval/questions.json`](eval/questions.json) |
| Tools for the Databricks project | [`databricks-app/agent/tools/orders.py`](databricks-app/agent/tools/orders.py) |
| System prompt for the real model | [`databricks-app/agent/system_prompt.txt`](databricks-app/agent/system_prompt.txt) |
| Script that adds both to the project | [`databricks-app/apply.py`](databricks-app/apply.py) |

Return rule: an order can be returned up to and including day 30 after delivery. It needs the status `delivered` and a delivery date that is not in the future.

Steps 1 to 5 need only [`uv`](https://docs.astral.sh/uv/). Steps 6 to 12 need a Databricks workspace.

## 1. Clone from GitHub

```sh
git clone https://github.com/aglivin/databricks-agent-lab.git
cd databricks-agent-lab
```

Run all commands from this folder, unless a step says otherwise.

## 2. Install

```sh
uv sync
```

## 3. Test

```sh
uv run pytest -q
```

## 4. Evaluate version 1: it fails

<p align="center"><a href="../docs/diagrams/evaluation.svg?raw=true"><img src="../docs/diagrams/evaluation.svg" width="480" alt="Evaluation loop: v1 fails, fix the rule, v2 passes"></a></p>

The first version of the rule counts the 30 days from the order date. It refuses returns that are allowed. It offers a return for a parcel that has not arrived.

```sh
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v1
```

The exit code is 1.

## 5. Evaluate version 2: it passes

The fixed version counts from the delivery date.

```sh
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v2
```

The scorers are plain Python, with no LLM judge. A score of 1.000 says nothing about a real model: a keyword fake stands in for it.

A separate run on 2027-01-01 used `system.ai.gpt-oss-20b` in a trial workspace: 12/12 right tool, 11/12 complete answers, 0 invented facts. The script for that run is not in this repository.

Results of your runs are in `.mlflow/`. To browse them, run this and open `http://127.0.0.1:5057`:

```sh
uv run mlflow ui --backend-store-uri sqlite:///.mlflow/mlflow.db --port 5057
```

## 6. Open the repository in Databricks

This step lets you read the code in your workspace. Steps 7 to 12 run on your computer.

1. Click **Workspace** in the sidebar.
2. Click **Create** > **Git folder**.
3. Paste `https://github.com/aglivin/databricks-agent-lab.git`.
4. Click **Create Git folder**.

A public repository needs no credentials. A private one needs a linked GitHub account. Use **Pull** in the Git dialog to get updates. See [Git folders](https://docs.databricks.com/aws/en/repos/git-operations-with-repos).

## 7. Create the Databricks project

You need the [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install). A workspace admin must turn on the Agent Memory Sessions preview.

Replace `<your-workspace-url>` with the address of your workspace. `demo` is the name of your sign-in profile, and you can choose another one.

```sh
uv tool install --python 3.12 databricks-agentbricks==0.14.0
databricks auth login --host "https://<your-workspace-url>" --profile demo
agentbricks login --profile demo
agentbricks init --framework langgraph ../my-agent
```

`init` creates the project next to this folder. It writes your profile, experiment path and store names for you. You do not type any ID.

The generated files belong to Databricks and are not part of this repository.

## 8. Add the order agent

```sh
uv run python 01-build-test-deploy-agent/databricks-app/apply.py ../my-agent
```

The script does this:

- copies `orders.py`, the system prompt, their test and the `support_agent` package;
- sets the system prompt in `agent/agent.py`, and replaces the default model of the template with `system.ai.gpt-oss-20b`;
- adds `support_agent` to the packages in `pyproject.toml`;
- deletes the two sample tools and removes their tests.

If the project looks different than expected, the script says why and changes nothing. It deletes a sample tool only if you have not changed it. A model that you chose stays.

You can run it again. If one of the copied files has other content, the script lists it and stops. To overwrite these files with the versions from this repository, add `--force`.

It is written for `databricks-agentbricks` 0.14.0. The script was tested on a fresh `init` with the offline tests. The dev and deploy runs below used the same changes made by hand.

## 9. Run the app locally

```sh
cd ../my-agent
uv sync
uv run pytest -q
agentbricks dev
```

Open `http://localhost:8000` and ask: `Can I return order A-1002?` The app calls the model in your workspace. Type your own questions: two sample buttons of the chat page name tools that are gone.

When you have finished chatting, press Ctrl+C in the terminal of `agentbricks dev`. The app and the local trace links stop with it, so look at the traces first.

## 10. Deploy

```sh
agentbricks deploy
agentbricks deployments logs agent-bricks-my-agent
```

The app runs with its own service principal, not with your account.

The run on 2027-01-01 took 3 min 44 s.

If the log command keeps streaming, press Ctrl+C when you see that the app has started. This does not stop the app.

## 11. Traces

Local traces work: `agentbricks dev` prints a Traces link.

Traces of the deployed app could not be opened in the trial workspace. The page returned 404.

## 12. Clean up

These commands have not been run. Check each name before you delete.

Deleting the deployment keeps the memory store, the session store and the traces experiment. Delete them too, but only if no other deployment uses them. The names are in `agent.toml`.

```sh
agentbricks deployments delete agent-bricks-my-agent --delete-source
agentbricks memory stores delete <memory-store-name>
agentbricks sessions stores delete <session-store-name>
databricks experiments get-by-name <experiment-name> --profile demo
databricks experiments delete-experiment <experiment-id> --profile demo
```

- `<memory-store-name>`: `name` under `[memory_store]` in `agent.toml`.
- `<session-store-name>`: `name` under `[session_store]`.
- `<experiment-name>`: `experiment_name` under `[tracing]`.
- `<experiment-id>`: the ID that `get-by-name` prints.

Source: [Agent Bricks CLI documentation](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli). The CLI is in Beta, so commands can change.
