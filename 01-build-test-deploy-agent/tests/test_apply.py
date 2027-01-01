import shutil
from pathlib import Path

import apply
import pytest

AGENT = """import os

MODEL = resolve_model_service() or "system.ai.some-model"

REQUIRE_APPROVAL = {"send_message": True}


def build(tools):
    return create_agent(
        tools=tools,
    )
"""
SMOKE = """def test_tools_autoregister():
    assert {"get_current_time", "send_message"}


def test_gated_tool_is_in_require_approval():
    assert "send_message"


def test_kept():
    assert True
"""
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
    shutil.rmtree(project / "support_agent", ignore_errors=True)
    assert apply.main([str(project)]) == 0
    assert "agent/agent.py" in capsys.readouterr().out
