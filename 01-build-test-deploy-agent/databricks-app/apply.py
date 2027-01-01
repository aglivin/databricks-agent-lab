import argparse
import ast
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
OWN_FILES = ("agent/tools/orders.py", "agent/system_prompt.txt", "tests/test_orders.py")
SAMPLE_TOOLS = {
    "agent/tools/sample_tool.py": "def get_current_time(",
    "agent/tools/send_message.py": "def send_message(",
}
SAMPLE_TESTS = ("test_tools_autoregister", "test_gated_tool_is_in_require_approval")
SAMPLE_NAMES = '{"get_current_time", "send_message"}'
ORDER_NAMES = '{"get_order_status", "check_return_eligibility"}'
MODEL = "system.ai.gpt-oss-20b"
PROMPT = 'SYSTEM_PROMPT = Path(__file__).with_name("system_prompt.txt").read_text().strip()'
KWARG = "        system_prompt=SYSTEM_PROMPT,\n"
TOOLS_KWARG = "        tools=tools,\n"


class Unexpected(Exception):
    pass


def replace_one(name: str, text: str, pattern: str, new: str) -> str:
    result, count = re.subn(pattern, lambda _: new, text, flags=re.MULTILINE)
    if count != 1:
        raise Unexpected(f"{name}: expected one line matching {pattern!r}, found {count}")
    return result


def wire_agent(name: str, text: str) -> str:
    text = replace_one(
        name,
        text,
        r'^MODEL = resolve_model_service\(\) or "system\.ai\.[\w.-]+"$',
        f'MODEL = resolve_model_service() or "{MODEL}"',
    )
    approval = r'^REQUIRE_APPROVAL = \{(?:"send_message": True)?\}$'
    text = replace_one(name, text, approval, "REQUIRE_APPROVAL = {}")
    if PROMPT not in text:
        if "SYSTEM_PROMPT" in text or "system_prompt=" in text:
            raise Unexpected(f"{name}: it already sets a system prompt")
        text = replace_one(
            name, text, r"^REQUIRE_APPROVAL = \{\}$", f"{PROMPT}\n\nREQUIRE_APPROVAL = {{}}"
        )
    if "from pathlib import Path\n" not in text:
        text = replace_one(name, text, r"^import os$", "import os\nfrom pathlib import Path")
    if KWARG not in text:
        text = replace_one(name, text, f"^{re.escape(TOOLS_KWARG)}", TOOLS_KWARG + KWARG)
    return text


def wire_packages(name: str, text: str) -> str:
    match = re.search(r"^packages = \[(.*)\]$", text, flags=re.MULTILINE)
    packages = re.findall(r'"([^"]+)"', match.group(1)) if match else []
    if not {"agent", "runtime"} <= set(packages):
        raise Unexpected(f'{name}: expected packages = ["agent", "runtime"]')
    if "support_agent" not in packages:
        packages.append("support_agent")
    line = "packages = [" + ", ".join(f'"{package}"' for package in packages) + "]"
    text = text[: match.start()] + line + text[match.end() :]
    tomllib.loads(text)
    return text


def drop_sample_tests(name: str, text: str) -> str:
    lines = text.splitlines(keepends=True)
    functions = [
        node
        for node in ast.parse(text).body
        if isinstance(node, ast.FunctionDef) and node.name in SAMPLE_TESTS
    ]
    for node in reversed(functions):
        start = min([node.lineno, *(item.lineno for item in node.decorator_list)]) - 1
        end = node.end_lineno
        while end < len(lines) and not lines[end].strip():
            end += 1
        del lines[start:end]
    result = "".join(lines)
    if "get_current_time" in result:
        raise Unexpected(f"{name}: a sample tool is used outside the known sample tests")
    return result


def swap_tool_names(name: str, text: str) -> str:
    if ORDER_NAMES not in text and SAMPLE_NAMES not in text:
        raise Unexpected(f"{name}: the list of sample tool names is not there")
    return text.replace(SAMPLE_NAMES, ORDER_NAMES)


def read(path: Path) -> str | None:
    return path.read_text() if path.is_file() else None


def plan(project: Path) -> dict[str, str | None]:
    edits = {
        "agent/agent.py": wire_agent,
        "pyproject.toml": wire_packages,
        "tests/test_agent.py": drop_sample_tests,
        "tests/test_demo_ui.py": swap_tool_names,
    }
    required = ("agent.toml", "agent/tools/__init__.py", *list(edits)[:3])
    missing = [name for name in required if not (project / name).is_file()]
    if missing:
        raise Unexpected(f"{', '.join(missing)}: not found. Run agentbricks init first")
    changes: dict[str, str | None] = {}
    for name, edit in edits.items():
        text = read(project / name)
        if text is not None:
            changes[name] = edit(name, text)
    for name, marker in SAMPLE_TOOLS.items():
        text = read(project / name)
        if text is not None:
            if marker not in text:
                raise Unexpected(f"{name}: this is not the sample tool")
            changes[name] = None
    for name in OWN_FILES:
        changes[name] = (HERE / name).read_text()
    for source in sorted((LAB / "support_agent").glob("*.py")):
        changes[f"support_agent/{source.name}"] = source.read_text()
    return {name: new for name, new in changes.items() if new != read(project / name)}


def apply(project: Path) -> list[str]:
    changes = plan(project)
    for name, text in changes.items():
        path = project / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return list(changes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Add the order agent to an Agent Bricks project.")
    parser.add_argument("project", type=Path, help="folder made by agentbricks init")
    project = parser.parse_args(argv).project
    try:
        changed = apply(project)
    except Unexpected as error:
        print(f"Nothing was changed. {error}", file=sys.stderr)
        return 1
    for name in changed:
        print(f"changed {name}")
    print(f"done: {len(changed)} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
