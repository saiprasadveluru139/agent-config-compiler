"""Lint rules over a configuration and its generated files.

Four rule families, all deterministic:

- ``literal-secret-value`` / ``malformed-secret-reference`` — an
  environment variable whose name is a secret name, or ends with one as
  a whole trailing segment (``FILESYSTEM_API_TOKEN``, ``database_password``;
  ``TOKEN_LIMIT`` is a count, not a secret, and is not flagged), must
  hold a ``${env:NAME}`` reference, never the value itself, and any
  value that tries to be a reference must be a well-formed one.
- ``oversized-instruction-file`` — the rendered instruction file must
  stay within the configured line limit; root instruction files are
  loaded into every session, so size is a real cost.
- ``contradictory-instructions`` — two instruction lines that give the
  same directive opposite polarity ("always run the tests" versus
  "never run the tests", "must restart the server" versus "must not
  restart the server").
- ``missing-generated-file`` / ``drifted-generated-file`` — a generated
  file on disk must be byte-identical to what the compiler produces
  from the current source; anything else is drift.
"""

from __future__ import annotations

import dataclasses
import pathlib
import re

from agent_config_compiler.compiler import CompiledFile, compile_configuration
from agent_config_compiler.source_configuration import (
    AgentConfiguration,
    is_environment_variable_reference,
)

SECRET_VARIABLE_NAME_ENDINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "credential",
    "credentials",
)


def is_secret_like_variable_name(variable_name: str) -> bool:
    """True when a variable name is, or ends with, a secret name.

    The secret word must be the whole name or a whole trailing segment:
    ``TOKEN_LIMIT`` (a count) and ``MONKEY`` (an animal) are not secrets.
    """
    normalised_name = variable_name.lower().replace("-", "_")
    return any(
        normalised_name == secret_ending
        or normalised_name.endswith("_" + secret_ending)
        for secret_ending in SECRET_VARIABLE_NAME_ENDINGS
    )
_ALWAYS_OR_NEVER_PATTERN = re.compile(r"^(always|never)\s+(.+)$")
_MUST_PATTERN = re.compile(r"^must\s+(not\s+)?(.+)$")
_LIST_MARKER_PATTERN = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+)")


@dataclasses.dataclass(frozen=True)
class LintProblem:
    """One lint finding. ``relative_path`` is None for source-level rules."""

    rule_name: str
    relative_path: str | None
    message: str


def lint_source_configuration(
    configuration: AgentConfiguration,
) -> tuple[LintProblem, ...]:
    """Rules that only need the source configuration."""
    problems: list[LintProblem] = []
    problems.extend(_find_secret_problems(configuration))
    problems.extend(_find_instruction_size_problems(configuration))
    problems.extend(_find_contradiction_problems(configuration))
    return tuple(problems)


def find_drift_problems(
    compiled_files: tuple[CompiledFile, ...],
    output_directory: str | pathlib.Path,
) -> tuple[LintProblem, ...]:
    """Compare compiled files against what is actually on disk."""
    output_root = pathlib.Path(output_directory)
    problems: list[LintProblem] = []
    checked_relative_paths: set[str] = set()
    for compiled_file in compiled_files:
        # Two targets can generate the same file (Codex and OpenCode
        # both write AGENTS.md, with identical contents); check each
        # distinct path once so a shared file is reported once.
        if compiled_file.relative_path in checked_relative_paths:
            continue
        checked_relative_paths.add(compiled_file.relative_path)
        on_disk_path = output_root / compiled_file.relative_path
        if not on_disk_path.is_file():
            problems.append(
                LintProblem(
                    rule_name="missing-generated-file",
                    relative_path=compiled_file.relative_path,
                    message=(
                        f"{compiled_file.relative_path} does not exist; "
                        "run the compile command to generate it"
                    ),
                )
            )
            continue
        on_disk_contents = on_disk_path.read_text(encoding="utf-8")
        if on_disk_contents != compiled_file.file_contents:
            problems.append(
                LintProblem(
                    rule_name="drifted-generated-file",
                    relative_path=compiled_file.relative_path,
                    message=(
                        f"{compiled_file.relative_path} differs from what "
                        "the compiler generates from the source file; "
                        "recompile, or move the hand edit into the source"
                    ),
                )
            )
    return tuple(problems)


def lint_configuration(
    configuration: AgentConfiguration,
    requested_target_names: tuple[str, ...] = (),
    output_directory: str | pathlib.Path | None = None,
) -> tuple[LintProblem, ...]:
    """All source rules, plus drift when an output directory is given."""
    problems = list(lint_source_configuration(configuration))
    if output_directory is not None:
        compiled_files = compile_configuration(configuration, requested_target_names)
        problems.extend(find_drift_problems(compiled_files, output_directory))
    return tuple(problems)


def _find_secret_problems(
    configuration: AgentConfiguration,
) -> tuple[LintProblem, ...]:
    problems: list[LintProblem] = []
    for server in configuration.servers:
        for variable_name, variable_value in server.environment_variables.items():
            if "${" in variable_value and not is_environment_variable_reference(
                variable_value
            ):
                problems.append(
                    LintProblem(
                        rule_name="malformed-secret-reference",
                        relative_path=None,
                        message=(
                            f"server {server.server_name}: environment variable "
                            f"{variable_name} has the value {variable_value!r}, "
                            "which looks like a reference but is not a complete "
                            "${env:VARIABLE_NAME} reference"
                        ),
                    )
                )
            elif (
                variable_value
                and is_secret_like_variable_name(variable_name)
                and not is_environment_variable_reference(variable_value)
            ):
                problems.append(
                    LintProblem(
                        rule_name="literal-secret-value",
                        relative_path=None,
                        message=(
                            f"server {server.server_name}: environment variable "
                            f"{variable_name} holds a literal value; secrets "
                            "must be written as a reference such as "
                            f"${{env:{variable_name}}} so the value itself "
                            "never lands in a generated file"
                        ),
                    )
                )
    return tuple(problems)


def _find_instruction_size_problems(
    configuration: AgentConfiguration,
) -> tuple[LintProblem, ...]:
    # The rendered file is the header line, a blank line, then the text.
    rendered_line_count = len(configuration.instruction_text.splitlines()) + 2
    if rendered_line_count > configuration.maximum_instruction_lines:
        return (
            LintProblem(
                rule_name="oversized-instruction-file",
                relative_path=None,
                message=(
                    f"the rendered instruction file would be "
                    f"{rendered_line_count} lines, over the configured limit "
                    f"of {configuration.maximum_instruction_lines}; shorten "
                    "the instruction text or raise the limit in [limits]"
                ),
            ),
        )
    return ()


def _find_contradiction_problems(
    configuration: AgentConfiguration,
) -> tuple[LintProblem, ...]:
    directives_by_phrase: dict[str, dict[bool, str]] = {}
    for raw_line in configuration.instruction_text.splitlines():
        extracted = _extract_directive(raw_line)
        if extracted is None:
            continue
        phrase, is_positive, original_line = extracted
        polarities = directives_by_phrase.setdefault(phrase, {})
        polarities.setdefault(is_positive, original_line)
    problems: list[LintProblem] = []
    for phrase, polarities in directives_by_phrase.items():
        if True in polarities and False in polarities:
            problems.append(
                LintProblem(
                    rule_name="contradictory-instructions",
                    relative_path=None,
                    message=(
                        "contradictory instructions: "
                        f"{polarities[True]!r} versus {polarities[False]!r} — "
                        "an agent told both will follow whichever it read last"
                    ),
                )
            )
    return tuple(problems)


def _extract_directive(raw_line: str) -> tuple[str, bool, str] | None:
    """Pull a (phrase, polarity, original line) directive out of a line.

    Returns None for lines that are not always/never/must directives.
    """
    cleaned_line = _LIST_MARKER_PATTERN.sub("", raw_line.strip())
    normalised_line = re.sub(r"\s+", " ", cleaned_line.lower()).rstrip(".")
    always_or_never_match = _ALWAYS_OR_NEVER_PATTERN.match(normalised_line)
    if always_or_never_match:
        return (
            always_or_never_match.group(2),
            always_or_never_match.group(1) == "always",
            cleaned_line,
        )
    must_match = _MUST_PATTERN.match(normalised_line)
    if must_match:
        return (
            must_match.group(2),
            must_match.group(1) is None,
            cleaned_line,
        )
    return None
