"""Loading and validating the single ``agent.toml`` source of truth.

The source file is plain TOML (parsed with the standard library's
``tomllib``, so the tool has no dependencies):

    targets = ["claude-code", "cursor"]      # optional; default is all.
                                             # A top-level key, so in TOML
                                             # it must appear before the
                                             # first [section] header.

    [project]
    name = "my-project"                      # optional

    [instructions]
    text = '''
    Always run the test suite before committing.
    '''

    [limits]
    maximum_instruction_lines = 300          # optional

    [[servers]]
    name = "filesystem"
    command = "npx"
    args = ["-y", "@modelcontextprotocol/server-filesystem", "."]

    [servers.environment_variables]
    PROJECT_ROOT = "."
    FILESYSTEM_API_TOKEN = "${env:FILESYSTEM_API_TOKEN}"

Environment variable values are either plain values or a single secret
*reference* of the form ``${env:VARIABLE_NAME}``. References are copied
into the generated files literally — the compiler never reads the
environment and never sees a secret value; each client resolves the
reference itself when it starts the server.
"""

from __future__ import annotations

import dataclasses
import pathlib
import re
import tomllib

from agent_config_compiler.target_definitions import ALL_TARGET_NAMES

DEFAULT_MAXIMUM_INSTRUCTION_LINES = 300

ENVIRONMENT_VARIABLE_REFERENCE_PATTERN = re.compile(
    r"^\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}$"
)
SERVER_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")

_KNOWN_TOP_LEVEL_KEYS = {"project", "instructions", "limits", "targets", "servers"}
_KNOWN_SERVER_KEYS = {"name", "command", "args", "environment_variables"}


class ConfigurationError(ValueError):
    """The source file exists but is not a valid agent configuration."""


@dataclasses.dataclass(frozen=True)
class McpServerDefinition:
    """One MCP server, exactly as the source file declares it."""

    server_name: str
    launch_command: str
    command_arguments: tuple[str, ...]
    environment_variables: dict[str, str]


@dataclasses.dataclass(frozen=True)
class AgentConfiguration:
    """A validated agent configuration, ready to compile."""

    project_name: str
    instruction_text: str
    servers: tuple[McpServerDefinition, ...]
    maximum_instruction_lines: int
    target_names: tuple[str, ...]  # empty means every known target


def is_environment_variable_reference(value: str) -> bool:
    """True when a value is exactly one ``${env:NAME}`` reference."""
    return ENVIRONMENT_VARIABLE_REFERENCE_PATTERN.match(value) is not None


def load_agent_configuration(
    configuration_file_path: str | pathlib.Path,
) -> AgentConfiguration:
    """Read, parse and validate an ``agent.toml`` file."""
    path = pathlib.Path(configuration_file_path)
    try:
        file_bytes = path.read_bytes()
    except OSError as error:
        raise ConfigurationError(
            f"cannot read the configuration file {path}: {error}"
        ) from error
    try:
        parsed_toml = tomllib.loads(file_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigurationError(
            f"the configuration file {path} is not valid TOML: {error}"
        ) from error
    return parse_agent_configuration(parsed_toml, source_description=str(path))


def parse_agent_configuration(
    parsed_toml: dict, source_description: str = "the configuration"
) -> AgentConfiguration:
    """Validate an already-parsed TOML document."""
    unknown_keys = sorted(set(parsed_toml) - _KNOWN_TOP_LEVEL_KEYS)
    if unknown_keys:
        raise ConfigurationError(
            f"{source_description} has unknown top-level key(s): "
            + ", ".join(unknown_keys)
            + "; known keys are: "
            + ", ".join(sorted(_KNOWN_TOP_LEVEL_KEYS))
        )

    project_section = _optional_table(parsed_toml, "project", source_description)
    _reject_unknown_section_keys(
        project_section, {"name"}, "project", source_description
    )
    project_name = project_section.get("name", "")
    if not isinstance(project_name, str):
        raise ConfigurationError(
            f"{source_description}: [project] name must be a string"
        )

    instructions_section = parsed_toml.get("instructions")
    if not isinstance(instructions_section, dict):
        raise ConfigurationError(
            f"{source_description}: an [instructions] section with a text "
            "value is required"
        )
    _reject_unknown_section_keys(
        instructions_section, {"text"}, "instructions", source_description
    )
    instruction_text = instructions_section.get("text")
    if not isinstance(instruction_text, str) or not instruction_text.strip():
        raise ConfigurationError(
            f"{source_description}: [instructions] text must be a non-empty string"
        )

    limits_section = _optional_table(parsed_toml, "limits", source_description)
    _reject_unknown_section_keys(
        limits_section, {"maximum_instruction_lines"}, "limits", source_description
    )
    maximum_instruction_lines = limits_section.get(
        "maximum_instruction_lines", DEFAULT_MAXIMUM_INSTRUCTION_LINES
    )
    if (
        not isinstance(maximum_instruction_lines, int)
        or isinstance(maximum_instruction_lines, bool)
        or maximum_instruction_lines < 1
    ):
        raise ConfigurationError(
            f"{source_description}: [limits] maximum_instruction_lines must "
            "be a positive whole number"
        )

    target_names = _parse_target_names(parsed_toml.get("targets"), source_description)
    servers = _parse_servers(parsed_toml.get("servers", []), source_description)

    return AgentConfiguration(
        project_name=project_name,
        instruction_text=instruction_text.strip(),
        servers=servers,
        maximum_instruction_lines=maximum_instruction_lines,
        target_names=target_names,
    )


def _reject_unknown_section_keys(
    section: dict,
    known_keys: set[str],
    section_name: str,
    source_description: str,
) -> None:
    unknown_keys = sorted(set(section) - known_keys)
    if unknown_keys:
        raise ConfigurationError(
            f"{source_description}: [{section_name}] has unknown key(s): "
            + ", ".join(unknown_keys)
            + " (a key written after a [section] header belongs to that "
            "section — top-level keys such as targets belong before the "
            "first header)"
        )


def _optional_table(
    parsed_toml: dict, section_name: str, source_description: str
) -> dict:
    section = parsed_toml.get(section_name, {})
    if not isinstance(section, dict):
        raise ConfigurationError(
            f"{source_description}: [{section_name}] must be a table"
        )
    return section


def _parse_target_names(raw_targets, source_description: str) -> tuple[str, ...]:
    if raw_targets is None:
        return ()
    if not isinstance(raw_targets, list) or not all(
        isinstance(target_name, str) for target_name in raw_targets
    ):
        raise ConfigurationError(
            f"{source_description}: targets must be a list of target names"
        )
    unknown_targets = [name for name in raw_targets if name not in ALL_TARGET_NAMES]
    if unknown_targets:
        raise ConfigurationError(
            f"{source_description}: unknown target(s): "
            + ", ".join(unknown_targets)
            + "; known targets are: "
            + ", ".join(ALL_TARGET_NAMES)
        )
    if len(set(raw_targets)) != len(raw_targets):
        raise ConfigurationError(
            f"{source_description}: targets lists a target more than once"
        )
    return tuple(raw_targets)


def _parse_servers(raw_servers, source_description: str) -> tuple[McpServerDefinition, ...]:
    if not isinstance(raw_servers, list):
        raise ConfigurationError(
            f"{source_description}: servers must be a list of [[servers]] tables"
        )
    servers: list[McpServerDefinition] = []
    seen_server_names: set[str] = set()
    for server_index, raw_server in enumerate(raw_servers):
        where = f"{source_description}: servers entry {server_index + 1}"
        if not isinstance(raw_server, dict):
            raise ConfigurationError(f"{where} must be a table")
        unknown_keys = sorted(set(raw_server) - _KNOWN_SERVER_KEYS)
        if unknown_keys:
            raise ConfigurationError(
                f"{where} has unknown key(s): " + ", ".join(unknown_keys)
            )
        server_name = raw_server.get("name")
        if not isinstance(server_name, str) or not SERVER_NAME_PATTERN.match(server_name):
            raise ConfigurationError(
                f"{where}: name must be a string of letters, digits, hyphens "
                "and underscores, starting with a letter or digit"
            )
        if server_name in seen_server_names:
            raise ConfigurationError(
                f"{where}: a server named {server_name!r} is already defined; "
                "server names must be unique"
            )
        seen_server_names.add(server_name)
        launch_command = raw_server.get("command")
        if not isinstance(launch_command, str) or not launch_command.strip():
            raise ConfigurationError(
                f"{where} ({server_name}): command must be a non-empty string"
            )
        command_arguments = raw_server.get("args", [])
        if not isinstance(command_arguments, list) or not all(
            isinstance(argument, str) for argument in command_arguments
        ):
            raise ConfigurationError(
                f"{where} ({server_name}): args must be a list of strings"
            )
        environment_variables = raw_server.get("environment_variables", {})
        if not isinstance(environment_variables, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in environment_variables.items()
        ):
            raise ConfigurationError(
                f"{where} ({server_name}): environment_variables must be a "
                "table of string values"
            )
        servers.append(
            McpServerDefinition(
                server_name=server_name,
                launch_command=launch_command,
                command_arguments=tuple(command_arguments),
                environment_variables=dict(environment_variables),
            )
        )
    return tuple(servers)
