"""The ``agent-config-compiler`` command line.

Two commands:

- ``compile`` — lint the source, then write every generated file.
  Refuses to write anything when the source has lint problems.
- ``check`` — lint the source and compare the generated files on disk
  against a fresh compile. This is the CI command.

Exit codes: 0 means success, 1 means lint problems or drift were
found, 2 means a setup error (the source file cannot be read or is
invalid, or an unknown target was requested).
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from agent_config_compiler.compiler import compile_configuration, write_compiled_files
from agent_config_compiler.linter import LintProblem, lint_configuration
from agent_config_compiler.source_configuration import (
    ConfigurationError,
    load_agent_configuration,
)

EXIT_SUCCESS = 0
EXIT_PROBLEMS_FOUND = 1
EXIT_SETUP_ERROR = 2


def main(argument_list: list[str] | None = None) -> int:
    argument_parser = _build_argument_parser()
    arguments = argument_parser.parse_args(argument_list)
    try:
        configuration = load_agent_configuration(arguments.source_file_path)
        requested_target_names = tuple(arguments.requested_target_names)
        if arguments.command_name == "compile":
            return _run_compile_command(
                configuration, requested_target_names, arguments.output_directory
            )
        return _run_check_command(
            configuration, requested_target_names, arguments.output_directory
        )
    except ConfigurationError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_SETUP_ERROR


def _run_compile_command(configuration, requested_target_names, output_directory) -> int:
    problems = lint_configuration(configuration, requested_target_names)
    if problems:
        _print_problems(problems)
        print(
            "compile wrote nothing: fix the problems above first",
            file=sys.stderr,
        )
        return EXIT_PROBLEMS_FOUND
    compiled_files = compile_configuration(configuration, requested_target_names)
    written_paths = write_compiled_files(compiled_files, output_directory)
    for compiled_file, written_path in zip(compiled_files, written_paths):
        print(f"{compiled_file.target_name}: wrote {written_path}")
    return EXIT_SUCCESS


def _run_check_command(configuration, requested_target_names, output_directory) -> int:
    problems = lint_configuration(
        configuration,
        requested_target_names,
        output_directory=output_directory,
    )
    if problems:
        _print_problems(problems)
        return EXIT_PROBLEMS_FOUND
    print("check passed: no lint problems and no drift")
    return EXIT_SUCCESS


def _print_problems(problems: tuple[LintProblem, ...]) -> None:
    for problem in problems:
        location = problem.relative_path or "agent.toml"
        print(f"{location}: [{problem.rule_name}] {problem.message}")
    print(f"{len(problems)} problem(s) found", file=sys.stderr)


def _build_argument_parser() -> argparse.ArgumentParser:
    argument_parser = argparse.ArgumentParser(
        prog="agent-config-compiler",
        description=(
            "Compile one agent.toml source of truth to the Claude Code, "
            "Cursor, VS Code and Codex configuration formats, and lint "
            "the result for drift, literal secrets, oversized instruction "
            "files and contradictory rules."
        ),
    )
    subparsers = argument_parser.add_subparsers(dest="command_name", required=True)
    for command_name, command_help in (
        ("compile", "lint the source and write every generated file"),
        ("check", "lint the source and fail on any drift from the generated files"),
    ):
        command_parser = subparsers.add_parser(command_name, help=command_help)
        command_parser.add_argument(
            "--source",
            dest="source_file_path",
            default="agent.toml",
            type=pathlib.Path,
            help="path to the source file (default: agent.toml)",
        )
        command_parser.add_argument(
            "--output-directory",
            dest="output_directory",
            default=".",
            type=pathlib.Path,
            help="directory the generated files live under (default: .)",
        )
        command_parser.add_argument(
            "--target",
            dest="requested_target_names",
            action="append",
            default=[],
            metavar="TARGET_NAME",
            help=(
                "compile only this target (repeatable); overrides the "
                "source file's targets list"
            ),
        )
    return argument_parser


if __name__ == "__main__":
    raise SystemExit(main())
