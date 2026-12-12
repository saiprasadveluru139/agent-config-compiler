"""Runnable demo: compile the example source, check it, then break it.

Run from the repository root:

    python examples/demo_compile_and_check.py

The demo compiles ``examples/agent.toml`` into a temporary directory,
verifies the check passes, then hand-edits one generated file and
verifies the check now fails with a drift problem naming that file —
the exact failure a CI job would report.
"""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from agent_config_compiler.compiler import compile_configuration, write_compiled_files
from agent_config_compiler.linter import lint_configuration
from agent_config_compiler.source_configuration import load_agent_configuration


def main() -> int:
    example_source_path = pathlib.Path(__file__).resolve().parent / "agent.toml"
    configuration = load_agent_configuration(example_source_path)

    with tempfile.TemporaryDirectory() as temporary_directory_name:
        output_directory = pathlib.Path(temporary_directory_name)
        compiled_files = compile_configuration(configuration)
        written_paths = write_compiled_files(compiled_files, output_directory)
        print(f"compiled {len(written_paths)} files from agent.toml:")
        for written_path in written_paths:
            print(f"  {written_path.relative_to(output_directory)}")

        clean_problems = lint_configuration(
            configuration, output_directory=output_directory
        )
        assert clean_problems == (), f"expected a clean check, got {clean_problems}"
        print("check on the fresh compile: no problems")

        drifted_path = output_directory / "AGENTS.md"
        drifted_path.write_text(
            drifted_path.read_text(encoding="utf-8") + "\nA hand edit.\n",
            encoding="utf-8",
        )
        drift_problems = lint_configuration(
            configuration, output_directory=output_directory
        )
        assert len(drift_problems) == 1, drift_problems
        assert drift_problems[0].rule_name == "drifted-generated-file"
        assert drift_problems[0].relative_path == "AGENTS.md"
        print(f"check after a hand edit: {drift_problems[0].message}")

    print("demo OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
