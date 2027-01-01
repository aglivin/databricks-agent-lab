import hashlib
from pathlib import Path

import apply
import pytest

AGENT = """import os

MODEL = resolve_model_service() or "system.ai.claude-sonnet-5-5"

# approval note
REQUIRE_APPROVAL = {"send_message": True}


def build(tools):
    return create_agent(
        tools=tools,
    )
"""
SMOKE_TESTS = {
    "test_tools_autoregister": (
        'def test_tools_autoregister():\n    assert {"get_current_time", "send_message"}\n'
    ),
    "test_gated_tool_is_in_require_approval": (
        'def test_gated_tool_is_in_require_approval():\n    assert "send_message"\n'
    ),
}
SMOKE = "\n\n".join([*SMOKE_TESTS.values(), "def test_kept():\n    assert True\n"])
UI_TEST = """def test_ui():
    assert {"get_current_time", "send_message"} <= set()
"""
FIXTURE = {
    "agent.toml": "schema_version = 1\n",
    "pyproject.toml": '[tool.hatch.build.targets.wheel]\npackages = ["agent", "runtime"]\n',
    "agent/agent.py": AGENT,
    "agent/tools/__init__.py": "",
    "agent/tools/sample_tool.py": "def get_current_time():\n    pass\n",
    "agent/tools/send_message.py": "def send_message():\n    pass\n",
    "tests/test_agent.py": SMOKE,
    "tests/test_demo_ui.py": UI_TEST,
}


@pytest.fixture(autouse=True)
def known_samples(monkeypatch):
    hashes = {
        name: hashlib.sha256(FIXTURE[name].encode()).hexdigest() for name in apply.SAMPLE_TOOLS
    }
    monkeypatch.setattr(apply, "SAMPLE_TOOLS", hashes)
    tests = {
        name: hashlib.sha256(SMOKE_TESTS[name].encode()).hexdigest() for name in apply.SAMPLE_TESTS
    }
    monkeypatch.setattr(apply, "SAMPLE_TESTS", tests)


@pytest.fixture
def project(tmp_path):
    for name, text in FIXTURE.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def snapshot(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): p.read_text() for p in root.rglob("*") if p.is_file()}


def test_apply_wires_the_order_agent(project):
    apply.apply(project)
    files = snapshot(project)
    agent = files["agent/agent.py"]
    assert 'or "system.ai.gpt-oss-20b"' in agent
    assert "REQUIRE_APPROVAL = {}" in agent
    assert "from pathlib import Path" in agent
    assert '"system_prompt.txt"' in agent
    assert "        system_prompt=SYSTEM_PROMPT,\n" in agent
    assert '["agent", "runtime", "support_agent"]' in files["pyproject.toml"]
    assert "agent/tools/sample_tool.py" not in files
    assert "agent/tools/send_message.py" not in files
    assert "get_current_time" not in files["tests/test_agent.py"]
    assert "def test_kept" in files["tests/test_agent.py"]
    assert "test_gated_tool" not in files["tests/test_agent.py"]
    assert '"get_order_status", "check_return_eligibility"' in files["tests/test_demo_ui.py"]
    for name in ("__init__", "agent", "data", "llm", "tools"):
        copied = files[f"support_agent/{name}.py"]
        assert copied == (apply.LAB / "support_agent" / f"{name}.py").read_text()
    for name in apply.OWN_FILES:
        assert files[name] == (apply.HERE / name).read_text()


def test_apply_twice_changes_nothing_more(project):
    apply.apply(project)
    first = snapshot(project)
    assert apply.apply(project) == []
    assert snapshot(project) == first


def test_apply_works_without_the_chat_app(project):
    (project / "tests/test_demo_ui.py").unlink()
    apply.apply(project)
    assert not (project / "tests/test_demo_ui.py").exists()


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("agent/agent.py", "MODEL = ", "CHAT_MODEL = "),
        ("agent/agent.py", '{"send_message": True}', '{"pay": True}'),
        ("agent/agent.py", "        tools=tools,\n", "        tools=all_tools,\n"),
        ("agent/agent.py", "import os\n", "import sys\n"),
        ("pyproject.toml", '"runtime"', '"server"'),
        ("tests/test_agent.py", "def test_kept", 'X = "get_current_time"\n\ndef test_kept'),
        ("tests/test_demo_ui.py", '"send_message"}', '"other"}'),
        ("agent/tools/sample_tool.py", "get_current_time", "my_own_tool"),
    ],
)
def test_unexpected_template_changes_nothing(project, name, old, new):
    path = project / name
    path.write_text(path.read_text().replace(old, new))
    before = snapshot(project)
    with pytest.raises(apply.Unexpected, match=Path(name).name):
        apply.apply(project)
    assert snapshot(project) == before


def test_a_folder_that_is_not_a_project_is_refused(tmp_path, capsys):
    assert apply.main([str(tmp_path)]) == 1
    assert "agentbricks init" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_main_reports_success(project, capsys):
    assert apply.main([str(project)]) == 0
    assert "agent/agent.py" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["agent/tools/sample_tool.py", "agent/tools/send_message.py"])
def test_a_changed_sample_tool_is_not_deleted(project, name):
    path = project / name
    path.write_text(path.read_text() + "x = 1\n")
    before = snapshot(project)
    for force in (False, True):
        with pytest.raises(apply.Unexpected, match=Path(name).name):
            apply.apply(project, force=force)
    assert snapshot(project) == before


def test_own_files_with_other_content_need_force(project, capsys):
    mine = ["agent/tools/orders.py", "support_agent/tools.py"]
    for name in mine:
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text("mine = 1\n")
    before = snapshot(project)
    assert apply.main([str(project)]) == 1
    error = capsys.readouterr().err
    assert all(name in error for name in mine)
    assert "--force" in error
    assert snapshot(project) == before
    assert apply.main([str(project), "--force"]) == 0
    assert "mine" not in (project / mine[0]).read_text()
    assert apply.apply(project) == []


@pytest.mark.parametrize("name", ["agent/agent.py", "tests/test_agent.py", "pyproject.toml"])
def test_a_broken_file_gives_a_short_message(project, name, capsys):
    path = project / name
    path.write_text(path.read_text() + "def (:\n")
    before = snapshot(project)
    assert apply.main([str(project)]) == 1
    assert Path(name).name in capsys.readouterr().err
    assert snapshot(project) == before


def test_a_read_only_file_changes_nothing(project):
    path = project / "pyproject.toml"
    path.chmod(0o444)
    before = snapshot(project)
    with pytest.raises(apply.Unexpected, match="pyproject.toml"):
        apply.apply(project)
    assert snapshot(project) == before


def test_a_failed_write_restores_the_originals(project, monkeypatch, capsys):
    before = snapshot(project)
    write = Path.write_bytes

    def failing(path, data):
        if path.name == "test_orders.py":
            raise OSError("disk full")
        return write(path, data)

    monkeypatch.setattr(Path, "write_bytes", failing)
    assert apply.main([str(project)]) == 1
    assert "disk full" in capsys.readouterr().err
    assert snapshot(project) == before
    assert not (project / "support_agent").exists()


def test_a_chosen_model_stays(project):
    apply.apply(project)
    path = project / "agent/agent.py"
    path.write_text(path.read_text().replace("gpt-oss-20b", "my-model"))
    assert apply.apply(project) == []
    assert "system.ai.my-model" in path.read_text()


@pytest.mark.parametrize("name", ["pyproject.toml", "agent/tools", "support_agent"])
def test_symlinks_are_refused(project, tmp_path_factory, name):
    outside = tmp_path_factory.mktemp("outside") / "target"
    path = project / name
    if path.exists():
        path.rename(outside)
    else:
        outside.mkdir()
    path.symlink_to(outside)
    before = snapshot(outside.parent)
    with pytest.raises(apply.Unexpected, match="link"):
        apply.apply(project)
    assert snapshot(outside.parent) == before
    assert path.is_symlink()


def test_the_prompt_does_not_split_the_approval_comment(project):
    apply.apply(project)
    agent = (project / "agent/agent.py").read_text()
    assert "# approval note\nREQUIRE_APPROVAL = {}" in agent
    assert agent.index("SYSTEM_PROMPT = ") < agent.index("# approval note")


def test_a_changed_sample_test_is_not_removed(project):
    path = project / "tests/test_agent.py"
    path.write_text(path.read_text().replace('assert "send_message"\n', "assert mine()\n"))
    before = snapshot(project)
    with pytest.raises(apply.Unexpected, match="test_gated_tool_is_in_require_approval"):
        apply.apply(project)
    assert snapshot(project) == before


def test_a_rerun_never_touches_the_model(project):
    apply.apply(project)
    path = project / "agent/agent.py"
    path.write_text(path.read_text().replace("gpt-oss-20b", "claude-sonnet-5-5"))
    assert apply.apply(project) == []
    assert "system.ai.claude-sonnet-5-5" in path.read_text()


def test_an_interrupt_removes_new_files_first_and_restores(project, monkeypatch):
    before = snapshot(project)
    write, unlink, undone = Path.write_bytes, Path.unlink, []
    interrupted = []

    def interrupting(path, data):
        if path.name == "test_orders.py" and not interrupted:
            interrupted.append(path)
            raise KeyboardInterrupt
        if interrupted:
            undone.append("old")
        return write(path, data)

    def removing(path, missing_ok=False):
        if interrupted:
            undone.append("new")
        return unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "write_bytes", interrupting)
    monkeypatch.setattr(Path, "unlink", removing)
    with pytest.raises(KeyboardInterrupt):
        apply.apply(project)
    assert snapshot(project) == before
    assert undone == sorted(undone)


def test_single_quoted_packages_are_kept(project):
    path = project / "pyproject.toml"
    path.write_text(path.read_text().replace('["agent", "runtime"]', "['agent', 'runtime', 'x']"))
    apply.apply(project)
    assert '["agent", "runtime", "x", "support_agent"]' in path.read_text()
