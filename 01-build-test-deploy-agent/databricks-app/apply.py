import argparse
import ast
import hashlib
import os
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
OWN_FILES = ("agent/tools/orders.py", "agent/system_prompt.txt", "tests/test_orders.py")
SAMPLE_TOOLS = {
    "agent/tools/sample_tool.py": (
        "4771e8e19db93d032b02c9d56f8c4d298f14b270372fde9bcc74d159ab560e05"
    ),
    "agent/tools/send_message.py": (
        "46fb915cd62b39887b908a5ac4f8b8e9c0778e0f77ae11fbc72f75fa84b6fe21"
    ),
}
SAMPLE_TESTS = {
    "test_tools_autoregister": ("d7d6c543d96eb2fa0a0f4a05222bed3d4d47c50844571ada06cea68ac80b7cfa"),
    "test_gated_tool_is_in_require_approval": (
        "45a59dbc27164dcb161c02bface40476fe79369300ffc1cca72fa049ba0ffb12"
    ),
}
SAMPLE_NAMES = '{"get_current_time", "send_message"}'
ORDER_NAMES = '{"get_order_status", "check_return_eligibility"}'
MODEL = "system.ai.gpt-oss-20b"
TEMPLATE_MODEL = "system.ai.claude-sonnet-5-5"
PROMPT = 'SYSTEM_PROMPT = Path(__file__).with_name("system_prompt.txt").read_text().strip()'
KWARG = "        system_prompt=SYSTEM_PROMPT,\n"
TOOLS_KWARG = "        tools=tools,\n"


class Unexpected(Exception):
    pass


class Broken(Exception):
    pass


def replace_one(name: str, text: str, pattern: str, new: str) -> str:
    result, count = re.subn(pattern, lambda _: new, text, flags=re.MULTILINE)
    if count != 1:
        raise Unexpected(f"{name}: expected one line matching {pattern!r}, found {count}")
    return result


def wire_agent(name: str, text: str) -> str:
    model = r'^MODEL = resolve_model_service\(\) or "(system\.ai\.[\w.-]+)"$'
    match = re.search(model, text, flags=re.MULTILINE)
    current = match.group(1) if match else ""
    first = PROMPT not in text
    chosen = MODEL if first and current == TEMPLATE_MODEL else current
    line = f'MODEL = resolve_model_service() or "{chosen}"'
    text = replace_one(name, text, model, line)
    approval = r'^REQUIRE_APPROVAL = \{(?:"send_message": True)?\}$'
    text = replace_one(name, text, approval, "REQUIRE_APPROVAL = {}")
    if PROMPT not in text:
        if "SYSTEM_PROMPT" in text or "system_prompt=" in text:
            raise Unexpected(f"{name}: it already sets a system prompt")
        text = replace_one(name, text, f"^{re.escape(line)}$", f"{line}\n\n{PROMPT}")
    if "from pathlib import Path\n" not in text:
        text = replace_one(name, text, r"^import os$", "import os\nfrom pathlib import Path")
    if KWARG not in text:
        text = replace_one(name, text, f"^{re.escape(TOOLS_KWARG)}", TOOLS_KWARG + KWARG)
    return text


def wire_packages(name: str, text: str) -> str:
    match = re.search(r"^packages = \[(.*)\]$", text, flags=re.MULTILINE)
    packages = tomllib.loads(match.group(0))["packages"] if match else []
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
        source = "".join(lines[start:end])
        if hashlib.sha256(source.encode()).hexdigest() != SAMPLE_TESTS[node.name]:
            raise Unexpected(f"{name}: {node.name} is not the original sample test")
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


def check_place(project: Path, name: str) -> None:
    path = project / name
    parts = [path, *path.parents][: len(Path(name).parts)]
    if any(part.is_symlink() for part in parts) or not path.resolve().is_relative_to(project):
        raise Unexpected(f"{name}: symbolic links are not supported")
    if path.exists() and not path.is_file():
        raise Unexpected(f"{name}: this is not a file")
    existing = next(part for part in [path, *path.parents] if part.exists())
    if existing != path and not existing.is_dir():
        raise Unexpected(f"{name}: a file is in the way of its folder")


def check_writable(project: Path, name: str) -> None:
    path = project / name
    existing = next(part for part in [path, *path.parents] if part.exists())
    folder = next(part for part in path.parents if part.exists())
    if not os.access(existing, os.W_OK) or not os.access(folder, os.W_OK):
        raise Unexpected(f"{name}: no permission to write")


def read(project: Path, name: str) -> str | None:
    check_place(project, name)
    path = project / name
    if not path.exists():
        return None
    try:
        return path.read_text()
    except (OSError, UnicodeDecodeError) as error:
        raise Unexpected(f"{name}: cannot be read ({error})") from error


def check_parses(name: str, text: str) -> None:
    try:
        if name.endswith(".py"):
            compile(text, name, "exec")
        elif name.endswith(".toml"):
            tomllib.loads(text)
    except (SyntaxError, ValueError) as error:
        raise Unexpected(f"{name}: does not parse ({error})") from error


def plan(project: Path, force: bool) -> dict[str, str | None]:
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
        text = read(project, name)
        if text is not None:
            check_parses(name, text)
            changes[name] = edit(name, text)
    for name, digest in SAMPLE_TOOLS.items():
        text = read(project, name)
        if text is not None:
            if hashlib.sha256(text.encode()).hexdigest() != digest:
                raise Unexpected(f"{name}: not the original sample tool. Move it away first")
            changes[name] = None
    own = {name: (HERE / name).read_text() for name in OWN_FILES}
    for source in sorted((LAB / "support_agent").glob("*.py")):
        own[f"support_agent/{source.name}"] = source.read_text()
    current = {name: read(project, name) for name in own}
    different = [name for name, new in own.items() if current[name] not in (None, new)]
    if different and not force:
        raise Unexpected(
            f"These files have other content: {', '.join(different)}. Use --force to overwrite them"
        )
    changes.update(own)
    changes = {name: new for name, new in changes.items() if new != read(project, name)}
    for name, new in changes.items():
        check_writable(project, name)
        if new is not None:
            check_parses(name, new)
    return changes


def missing_folders(path: Path) -> list[Path]:
    return [folder for folder in path.parents if not folder.exists()]


def restore(originals: dict[Path, bytes | None], folders: list[Path]) -> None:
    for path, data in originals.items():
        if data is None:
            path.unlink(missing_ok=True)
    for folder in sorted(folders, key=lambda item: len(item.parts), reverse=True):
        if folder.exists():
            folder.rmdir()
    for path, data in originals.items():
        if data is not None:
            path.write_bytes(data)


def write(project: Path, changes: dict[str, str | None]) -> None:
    originals: dict[Path, bytes | None] = {}
    folders: list[Path] = []
    try:
        for name, text in changes.items():
            path = project / name
            originals[path] = path.read_bytes() if path.exists() else None
            if text is None:
                path.unlink()
                continue
            folders += missing_folders(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
    except (OSError, KeyboardInterrupt) as error:
        try:
            restore(originals, folders)
        except OSError as second:
            names = ", ".join(changes)
            raise Broken(f"Writing failed ({error}). Check these files: {names}") from second
        if isinstance(error, KeyboardInterrupt):
            raise
        raise Unexpected(f"Writing failed ({error})") from error


def apply(project: Path, force: bool = False) -> list[str]:
    project = project.resolve()
    changes = plan(project, force)
    write(project, changes)
    return list(changes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Add the order agent to an Agent Bricks project.")
    parser.add_argument("project", type=Path, help="folder made by agentbricks init")
    parser.add_argument("--force", action="store_true", help="overwrite our copied files")
    args = parser.parse_args(argv)
    try:
        changed = apply(args.project, args.force)
    except Unexpected as error:
        print(f"Nothing was changed. {error}", file=sys.stderr)
        return 1
    except Broken as error:
        print(error, file=sys.stderr)
        return 1
    for name in changed:
        print(f"changed {name}")
    print(f"done: {len(changed)} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
