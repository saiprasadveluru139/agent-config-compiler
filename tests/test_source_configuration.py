import pathlib

import pytest

from agent_config_compiler.source_configuration import (
    ConfigurationError,
    is_environment_variable_reference,
    load_agent_configuration,
    parse_agent_configuration,
)

VALID_CONFIGURATION_TEXT = """
targets = ["claude-code", "vscode"]

[project]
name = "example-project"

[instructions]
text = '''
Always run the test suite before committing.
Never edit a generated file by hand.
'''

[[servers]]
name = "filesystem"
command = "npx"
args = ["-y", "@modelcontextprotocol/server-filesystem", "."]

[servers.environment_variables]
PROJECT_ROOT = "."
FILESYSTEM_API_TOKEN = "${env:FILESYSTEM_API_TOKEN}"

[[servers]]
name = "local-notes"
command = "python"
args = ["-m", "notes_server"]
"""


def write_configuration(tmp_path: pathlib.Path, text: str) -> pathlib.Path:
    configuration_path = tmp_path / "agent.toml"
    configuration_path.write_text(text, encoding="utf-8")
    return configuration_path


def test_loads_a_complete_configuration(tmp_path):
    configuration = load_agent_configuration(
        write_configuration(tmp_path, VALID_CONFIGURATION_TEXT)
    )
    assert configuration.project_name == "example-project"
    assert configuration.instruction_text.startswith("Always run the test suite")
    assert configuration.target_names == ("claude-code", "vscode")
    assert configuration.maximum_instruction_lines == 300
    assert [server.server_name for server in configuration.servers] == [
        "filesystem",
        "local-notes",
    ]
    filesystem_server = configuration.servers[0]
    assert filesystem_server.launch_command == "npx"
    assert filesystem_server.command_arguments == (
        "-y",
        "@modelcontextprotocol/server-filesystem",
        ".",
    )
    assert filesystem_server.environment_variables == {
        "PROJECT_ROOT": ".",
        "FILESYSTEM_API_TOKEN": "${env:FILESYSTEM_API_TOKEN}",
    }
    assert configuration.servers[1].environment_variables == {}


def test_defaults_apply_when_optional_sections_are_absent():
    configuration = parse_agent_configuration(
        {"instructions": {"text": "Be careful."}}
    )
    assert configuration.project_name == ""
    assert configuration.servers == ()
    assert configuration.target_names == ()
    assert configuration.maximum_instruction_lines == 300


def test_environment_variable_reference_recognition():
    assert is_environment_variable_reference("${env:MY_TOKEN}")
    assert is_environment_variable_reference("${env:_private_2}")
    assert not is_environment_variable_reference("${env:}")
    assert not is_environment_variable_reference("${MY_TOKEN}")
    assert not is_environment_variable_reference("prefix-${env:MY_TOKEN}")
    assert not is_environment_variable_reference("plain-value")


def test_a_targets_key_inside_a_section_is_an_error_not_silently_ignored():
    # In TOML, a bare key written after a [section] header belongs to that
    # section, so a misplaced `targets` must fail loudly instead of being
    # dropped.
    with pytest.raises(ConfigurationError, match="instructions.*unknown key"):
        parse_agent_configuration(
            {"instructions": {"text": "Be careful.", "targets": ["cursor"]}}
        )


def test_missing_instructions_section_is_an_error():
    with pytest.raises(ConfigurationError, match="instructions"):
        parse_agent_configuration({})


def test_empty_instruction_text_is_an_error():
    with pytest.raises(ConfigurationError, match="non-empty"):
        parse_agent_configuration({"instructions": {"text": "   "}})


def test_unknown_top_level_key_is_an_error():
    with pytest.raises(ConfigurationError, match="unknown top-level"):
        parse_agent_configuration(
            {"instructions": {"text": "Be careful."}, "surprise": {}}
        )


def test_unknown_target_is_an_error():
    with pytest.raises(ConfigurationError, match="unknown target"):
        parse_agent_configuration(
            {"instructions": {"text": "Be careful."}, "targets": ["emacs"]}
        )


def test_duplicate_server_names_are_an_error():
    with pytest.raises(ConfigurationError, match="already defined"):
        parse_agent_configuration(
            {
                "instructions": {"text": "Be careful."},
                "servers": [
                    {"name": "files", "command": "a"},
                    {"name": "files", "command": "b"},
                ],
            }
        )


def test_server_without_a_command_is_an_error():
    with pytest.raises(ConfigurationError, match="command"):
        parse_agent_configuration(
            {"instructions": {"text": "Be careful."}, "servers": [{"name": "files"}]}
        )


def test_non_string_arguments_are_an_error():
    with pytest.raises(ConfigurationError, match="args"):
        parse_agent_configuration(
            {
                "instructions": {"text": "Be careful."},
                "servers": [{"name": "files", "command": "run", "args": [1]}],
            }
        )


def test_invalid_toml_is_a_configuration_error(tmp_path):
    configuration_path = write_configuration(tmp_path, "this is = = not toml")
    with pytest.raises(ConfigurationError, match="not valid TOML"):
        load_agent_configuration(configuration_path)


def test_missing_file_is_a_configuration_error(tmp_path):
    with pytest.raises(ConfigurationError, match="cannot read"):
        load_agent_configuration(tmp_path / "does-not-exist.toml")


def test_maximum_instruction_lines_must_be_positive():
    with pytest.raises(ConfigurationError, match="maximum_instruction_lines"):
        parse_agent_configuration(
            {
                "instructions": {"text": "Be careful."},
                "limits": {"maximum_instruction_lines": 0},
            }
        )
