# 01: Build, test and deploy an AI agent on Databricks

A small order-support agent for a fictional shop. Video link: coming soon.

| Part | File |
|---|---|
| Synthetic orders, fixed "today" 2027-01-15 | [`support_agent/data.py`](support_agent/data.py) |
| Tools: order status, return eligibility | [`support_agent/tools.py`](support_agent/tools.py) |
| Model interface and deterministic fake | [`support_agent/llm.py`](support_agent/llm.py) |
| Agent: answers only from tool data | [`support_agent/agent.py`](support_agent/agent.py) |
| 12 questions with expected facts | [`eval/questions.json`](eval/questions.json) |

Return rule: an order can be returned up to and including day 30 after delivery. It needs the status `delivered` and a delivery date that is not in the future.

Run all commands from the repository root.

## 1. Create

```sh
uv sync
```

Create the Databricks project outside this repository. You need the Databricks CLI, `uv`, and the Agent Memory Sessions preview turned on by a workspace admin.

| Command | State |
|---|---|
| `uv tool install --python 3.12 databricks-agentbricks` | not run yet |
| `databricks auth login --host "https://<your-workspace-url>" --profile demo` | not run yet |
| `agentbricks login --profile demo` | not run yet |
| `agentbricks init --framework langgraph my-agent` | not run yet |

Then copy `support_agent/` into the new project and register `get_order_status` and `check_return_eligibility` from `support_agent/tools.py` in `agent/agent.py`. They take only the order number, so the model cannot choose the date or see the orders table. This wiring has not been tried in the real template yet.

## 2. Test

```sh
uv run pytest -q
```

## 3. Evaluate

The first version of the rule counts the 30 days from the order date. It refuses returns that are allowed, and offers a return for a parcel that has not arrived:

```sh
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v1
```

The fixed version counts from the delivery date:

```sh
uv run python 01-build-test-deploy-agent/eval/evaluate.py --rule v2
```

The scorers are plain Python, with no LLM judge. Each failed question is printed with the expected facts and the answer. A score of 1.000 says nothing about a real model: here a keyword fake stands in for it.

Results are stored in `.mlflow/`. To browse them, run this from the repository root and open `http://127.0.0.1:5057` (on macOS the default port 5000 is taken by AirPlay):

```sh
uv run mlflow ui --backend-store-uri sqlite:///.mlflow/mlflow.db --port 5057
```

## 4. Deploy

In the project from step 1:

| Command | State |
|---|---|
| `agentbricks dev` (chat on `http://localhost:8000`, uses Databricks model serving) | not run yet |
| `agentbricks deploy` | not run yet |
| `agentbricks deployments logs agent-bricks-my-agent` | not run yet |

## 5. Clean up

Deleting the deployment keeps the memory store, the session store and the traces experiment. Delete them too, but only if no other deployment uses them. The names are in `agent.toml`.

| Command | State |
|---|---|
| `agentbricks deployments delete agent-bricks-my-agent --delete-source` | not run yet |
| `agentbricks memory stores delete <memory-store-name>` | not run yet |
| `agentbricks sessions stores delete <session-store-name>` | not run yet |
| `databricks experiments get-by-name <experiment-name>` | not run yet |
| `databricks experiments delete-experiment <experiment-id>` | not run yet |

Source: [Agent Bricks CLI documentation](https://docs.databricks.com/aws/en/agents/custom-agents/agent-bricks-cli).
