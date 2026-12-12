import json
import pathlib
import subprocess
import sys

from agent_config_compiler.cli import main

SOURCE_TEXT = """
targets = ["claude-code", "codex"]

[instructions]
text = '''
Always run the test suite before committing.
'''

[[servers]]
name = "filesystem"
command = "npx"
args = ["-y", "@modelcontextprotocol/server-filesystem", "."]

[servers.environment_variables]
FILESYSTEM_API_TOKEN = "${env:FILESYSTEM_API_TOKEN}"
"""


def write_source(tmp_path: pathlib.Path, text: str = SOURCE_TEXT) -> pathlib.Path:
    source_path = tmp_path / "agent.toml"
    source_path.write_text(text, encoding="utf-8")
    return source_path


def test_compile_writes_the_selected_targets(tmp_path, capsys):
    write_source(tmp_path)
    exit_code = main(
        ["compile", "--source", str(tmp_path / "agent.toml"),
         "--output-directory", str(tmp_path)]
    )
    assert exit_code == 0
    document = json.loads((tmp_path / ".mcp.json").read_text(encoding="utf-8"))
    assert document["mcpServers"]["filesystem"]["command"] == "npx"
    assert (tmp_path / "AGENTS.md").is_file()
    assert not (tmp_path / ".cursorrules").exists()  # cursor not selected
    assert "wrote" in capsys.readouterr().out


def test_check_passes_right_after_compile(tmp_path):
    write_source(tmp_path)
    arguments = [
        "--source", str(tmp_path / "agent.toml"),
        "--output-directory", str(tmp_path),
    ]
    assert main(["compile", *arguments]) == 0
    assert main(["check", *arguments]) == 0


def test_check_fails_on_drift(tmp_path):
    write_source(tmp_path)
    arguments = [
        "--source", str(tmp_path / "agent.toml"),
        "--output-directory", str(tmp_path),
    ]
    assert main(["compile", *arguments]) == 0
    instructions_path = tmp_path / "CLAUDE.md"
    instructions_path.write_text(
        instructions_path.read_text(encoding="utf-8") + "\nHand edit.\n",
        encoding="utf-8",
    )
    assert main(["check", *arguments]) == 1


def test_compile_refuses_to_write_a_source_with_a_literal_secret(tmp_path):
    write_source(
        tmp_path,
        SOURCE_TEXT.replace(
            '"${env:FILESYSTEM_API_TOKEN}"', '"sk-live-written-in-plain-text"'
        ),
    )
    exit_code = main(
        ["compile", "--source", str(tmp_path / "agent.toml"),
         "--output-directory", str(tmp_path)]
    )
    assert exit_code == 1
    assert not (tmp_path / ".mcp.json").exists()


def test_a_missing_source_file_is_a_setup_error(tmp_path):
    exit_code = main(
        ["check", "--source", str(tmp_path / "nope.toml"),
         "--output-directory", str(tmp_path)]
    )
    assert exit_code == 2


def test_an_unknown_target_is_a_setup_error(tmp_path):
    write_source(tmp_path)
    exit_code = main(
        ["compile", "--source", str(tmp_path / "agent.toml"),
         "--output-directory", str(tmp_path), "--target", "emacs"]
    )
    assert exit_code == 2


def test_the_demo_script_runs_end_to_end():
    repository_root = pathlib.Path(__file__).resolve().parent.parent
    completed_process = subprocess.run(
        [sys.executable, str(repository_root / "examples" / "demo_compile_and_check.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed_process.returncode == 0, completed_process.stderr
    assert "demo OK" in completed_process.stdout
    assert "drifted-generated-file" not in completed_process.stdout  # message text only
    assert "differs from what the compiler generates" in completed_process.stdout
