import json
import tomllib

import pytest

from agent_config_compiler.compiler import (
    compile_configuration,
    resolve_target_names,
    write_compiled_files,
)
from agent_config_compiler.source_configuration import (
    ConfigurationError,
    parse_agent_configuration,
)

CONFIGURATION = parse_agent_configuration(
    {
        "instructions": {
            "text": "Always run the test suite before committing."
        },
        "servers": [
            {
                "name": "filesystem",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "."],
                "environment_variables": {
                    "PROJECT_ROOT": ".",
                    "FILESYSTEM_API_TOKEN": "${env:FILESYSTEM_API_TOKEN}",
                },
            },
            {"name": "local-notes", "command": "python"},
        ],
    }
)


def compiled_by_path(configuration=CONFIGURATION, requested=()):
    return {
        compiled_file.relative_path: compiled_file.file_contents
        for compiled_file in compile_configuration(configuration, requested)
    }


def test_compiles_every_target_by_default():
    paths = set(compiled_by_path())
    assert paths == {
        ".mcp.json",
        "CLAUDE.md",
        ".cursor/mcp.json",
        ".cursorrules",
        ".vscode/mcp.json",
        ".github/copilot-instructions.md",
        ".codex/config.toml",
        "AGENTS.md",
        ".gemini/settings.json",
        "GEMINI.md",
        "opencode.json",
    }


def test_claude_code_and_cursor_use_the_mcp_servers_key():
    for path in (".mcp.json", ".cursor/mcp.json"):
        document = json.loads(compiled_by_path()[path])
        assert set(document) == {"mcpServers"}
        filesystem_entry = document["mcpServers"]["filesystem"]
        assert filesystem_entry["command"] == "npx"
        assert filesystem_entry["args"] == [
            "-y",
            "@modelcontextprotocol/server-filesystem",
            ".",
        ]
        # The secret reference is copied through literally, never resolved.
        assert filesystem_entry["env"] == {
            "PROJECT_ROOT": ".",
            "FILESYSTEM_API_TOKEN": "${env:FILESYSTEM_API_TOKEN}",
        }
        # Empty args/env are omitted rather than written as empty values.
        assert document["mcpServers"]["local-notes"] == {"command": "python"}


def test_gemini_uses_the_mcp_servers_key_in_its_settings_file():
    # Gemini CLI's project settings live in .gemini/settings.json and its
    # MCP entries use the same command/args/env shape under "mcpServers"
    # (per Google's Gemini CLI configuration documentation).
    document = json.loads(compiled_by_path()[".gemini/settings.json"])
    assert set(document) == {"mcpServers"}
    filesystem_entry = document["mcpServers"]["filesystem"]
    assert filesystem_entry["command"] == "npx"
    assert filesystem_entry["args"] == [
        "-y",
        "@modelcontextprotocol/server-filesystem",
        ".",
    ]
    assert filesystem_entry["env"]["FILESYSTEM_API_TOKEN"] == (
        "${env:FILESYSTEM_API_TOKEN}"
    )
    assert document["mcpServers"]["local-notes"] == {"command": "python"}


def test_opencode_uses_its_own_nested_dialect():
    # Per OpenCode's MCP documentation: servers sit under mcp.servers,
    # a local server carries "type": "local" and one combined command
    # array, environment variables go under "environment", and a secret
    # reference is written in OpenCode's {env:NAME} syntax.
    document = json.loads(compiled_by_path()["opencode.json"])
    assert document["$schema"] == "https://opencode.ai/config.json"
    filesystem_entry = document["mcp"]["servers"]["filesystem"]
    assert filesystem_entry["type"] == "local"
    assert filesystem_entry["command"] == [
        "npx",
        "-y",
        "@modelcontextprotocol/server-filesystem",
        ".",
    ]
    assert filesystem_entry["environment"] == {
        "PROJECT_ROOT": ".",
        "FILESYSTEM_API_TOKEN": "{env:FILESYSTEM_API_TOKEN}",
    }
    assert document["mcp"]["servers"]["local-notes"] == {
        "type": "local",
        "command": ["python"],
    }


def test_codex_and_opencode_share_the_same_agents_file():
    compiled_files = compile_configuration(CONFIGURATION)
    agents_entries = [
        compiled_file
        for compiled_file in compiled_files
        if compiled_file.relative_path == "AGENTS.md"
    ]
    assert {entry.target_name for entry in agents_entries} == {
        "codex",
        "opencode",
    }
    assert len({entry.file_contents for entry in agents_entries}) == 1


def test_vscode_uses_the_servers_key():
    document = json.loads(compiled_by_path()[".vscode/mcp.json"])
    assert set(document) == {"servers"}
    assert document["servers"]["filesystem"]["command"] == "npx"


def test_codex_output_is_valid_toml_with_the_same_servers():
    document = tomllib.loads(compiled_by_path()[".codex/config.toml"])
    filesystem_entry = document["mcp_servers"]["filesystem"]
    assert filesystem_entry["command"] == "npx"
    assert filesystem_entry["args"] == [
        "-y",
        "@modelcontextprotocol/server-filesystem",
        ".",
    ]
    assert filesystem_entry["env"]["FILESYSTEM_API_TOKEN"] == (
        "${env:FILESYSTEM_API_TOKEN}"
    )
    assert document["mcp_servers"]["local-notes"] == {"command": "python"}


def test_instruction_files_carry_the_header_and_the_shared_text():
    files = compiled_by_path()
    for path in (
        "CLAUDE.md",
        "AGENTS.md",
        "GEMINI.md",
        ".github/copilot-instructions.md",
    ):
        assert files[path].startswith("<!-- Generated by agent-config-compiler")
        assert "Always run the test suite before committing." in files[path]
    assert files[".cursorrules"].startswith("Generated by agent-config-compiler")
    assert "<!--" not in files[".cursorrules"]


def test_compilation_is_deterministic():
    assert compiled_by_path() == compiled_by_path()


def test_source_target_selection_is_respected():
    configuration = parse_agent_configuration(
        {
            "instructions": {"text": "Be careful."},
            "targets": ["cursor"],
        }
    )
    assert set(compiled_by_path(configuration)) == {
        ".cursor/mcp.json",
        ".cursorrules",
    }


def test_an_explicit_request_overrides_the_source_selection():
    assert resolve_target_names(CONFIGURATION, ("vscode",)) == ("vscode",)
    with pytest.raises(ConfigurationError, match="unknown target"):
        resolve_target_names(CONFIGURATION, ("emacs",))


def test_a_target_requested_more_than_once_is_an_error():
    # The source file's own targets list already rejects duplicates; a
    # repeated --target flag must not slip past and compile (and write)
    # the same target's files twice.
    with pytest.raises(ConfigurationError, match="more than once"):
        resolve_target_names(CONFIGURATION, ("codex", "codex"))
    with pytest.raises(ConfigurationError, match="more than once"):
        compile_configuration(CONFIGURATION, ("cursor", "codex", "cursor"))


def test_write_compiled_files_creates_nested_directories(tmp_path):
    written_paths = write_compiled_files(
        compile_configuration(CONFIGURATION), tmp_path
    )
    assert len(written_paths) == 12
    assert (tmp_path / ".vscode" / "mcp.json").is_file()
    assert (tmp_path / ".github" / "copilot-instructions.md").is_file()
    on_disk = (tmp_path / ".mcp.json").read_text(encoding="utf-8")
    assert on_disk == compiled_by_path()[".mcp.json"]
