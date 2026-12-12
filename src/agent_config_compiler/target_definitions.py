"""The client formats the compiler can generate, described as data.

Each target names where its MCP server configuration file lives, which
top-level key that client's dialect uses for the server map, how its MCP
file is encoded, and where its instruction file lives. Adding a client
means adding one entry here plus, for a new encoding, one renderer in
``compiler.py``.
"""

from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class TargetDefinition:
    """One client format the compiler can write."""

    target_name: str
    mcp_configuration_relative_path: str
    mcp_servers_top_level_key: str | None
    mcp_configuration_encoding: str  # "json", "toml" or "opencode-json"
    instruction_file_relative_path: str
    instruction_file_is_markdown: bool


TARGET_DEFINITIONS_BY_NAME: dict[str, TargetDefinition] = {
    "claude-code": TargetDefinition(
        target_name="claude-code",
        mcp_configuration_relative_path=".mcp.json",
        mcp_servers_top_level_key="mcpServers",
        mcp_configuration_encoding="json",
        instruction_file_relative_path="CLAUDE.md",
        instruction_file_is_markdown=True,
    ),
    "cursor": TargetDefinition(
        target_name="cursor",
        mcp_configuration_relative_path=".cursor/mcp.json",
        mcp_servers_top_level_key="mcpServers",
        mcp_configuration_encoding="json",
        instruction_file_relative_path=".cursorrules",
        instruction_file_is_markdown=False,
    ),
    "vscode": TargetDefinition(
        target_name="vscode",
        mcp_configuration_relative_path=".vscode/mcp.json",
        mcp_servers_top_level_key="servers",
        mcp_configuration_encoding="json",
        instruction_file_relative_path=".github/copilot-instructions.md",
        instruction_file_is_markdown=True,
    ),
    "codex": TargetDefinition(
        target_name="codex",
        mcp_configuration_relative_path=".codex/config.toml",
        mcp_servers_top_level_key=None,
        mcp_configuration_encoding="toml",
        instruction_file_relative_path="AGENTS.md",
        instruction_file_is_markdown=True,
    ),
    "gemini": TargetDefinition(
        target_name="gemini",
        mcp_configuration_relative_path=".gemini/settings.json",
        mcp_servers_top_level_key="mcpServers",
        mcp_configuration_encoding="json",
        instruction_file_relative_path="GEMINI.md",
        instruction_file_is_markdown=True,
    ),
    "opencode": TargetDefinition(
        target_name="opencode",
        mcp_configuration_relative_path="opencode.json",
        mcp_servers_top_level_key=None,
        mcp_configuration_encoding="opencode-json",
        # OpenCode reads the same project-root AGENTS.md as Codex, so
        # selecting both targets writes that one file with the same
        # contents (the two compiled entries are byte-identical).
        instruction_file_relative_path="AGENTS.md",
        instruction_file_is_markdown=True,
    ),
}

ALL_TARGET_NAMES: tuple[str, ...] = tuple(TARGET_DEFINITIONS_BY_NAME)
