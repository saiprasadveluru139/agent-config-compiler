from agent_config_compiler.compiler import compile_configuration, write_compiled_files
from agent_config_compiler.linter import (
    find_drift_problems,
    lint_configuration,
    lint_source_configuration,
)
from agent_config_compiler.source_configuration import parse_agent_configuration

CLEAN_CONFIGURATION = parse_agent_configuration(
    {
        "instructions": {"text": "Always run the test suite before committing."},
        "servers": [
            {
                "name": "filesystem",
                "command": "npx",
                "environment_variables": {
                    "PROJECT_ROOT": ".",
                    "FILESYSTEM_API_TOKEN": "${env:FILESYSTEM_API_TOKEN}",
                },
            }
        ],
    }
)


def configuration_with_environment(environment_variables):
    return parse_agent_configuration(
        {
            "instructions": {"text": "Be careful."},
            "servers": [
                {
                    "name": "some-server",
                    "command": "run",
                    "environment_variables": environment_variables,
                }
            ],
        }
    )


def rule_names(problems):
    return [problem.rule_name for problem in problems]


def test_a_clean_configuration_has_no_problems():
    assert lint_source_configuration(CLEAN_CONFIGURATION) == ()


def test_a_literal_secret_value_is_flagged():
    problems = lint_source_configuration(
        configuration_with_environment({"SERVICE_API_KEY": "sk-live-123456"})
    )
    assert rule_names(problems) == ["literal-secret-value"]
    assert "SERVICE_API_KEY" in problems[0].message


def test_a_secret_reference_is_not_flagged():
    problems = lint_source_configuration(
        configuration_with_environment(
            {"SERVICE_API_KEY": "${env:SERVICE_API_KEY}"}
        )
    )
    assert problems == ()


def test_a_plain_value_for_a_non_secret_name_is_not_flagged():
    problems = lint_source_configuration(
        configuration_with_environment({"REGION": "us-east-1", "TOKEN_LIMIT": "4000"})
    )
    assert problems == ()


def test_a_malformed_reference_is_flagged_even_for_a_plain_name():
    problems = lint_source_configuration(
        configuration_with_environment({"CONFIG_PATH": "prefix-${env:HOME}"})
    )
    assert rule_names(problems) == ["malformed-secret-reference"]


def test_an_oversized_instruction_file_is_flagged():
    configuration = parse_agent_configuration(
        {
            "instructions": {"text": "\n".join(f"Rule number {n}." for n in range(20))},
            "limits": {"maximum_instruction_lines": 10},
        }
    )
    problems = lint_source_configuration(configuration)
    assert rule_names(problems) == ["oversized-instruction-file"]
    assert "22 lines" in problems[0].message


def test_always_and_never_on_the_same_phrase_contradict():
    configuration = parse_agent_configuration(
        {
            "instructions": {
                "text": "Always run the tests.\nNever run the tests."
            }
        }
    )
    problems = lint_source_configuration(configuration)
    assert rule_names(problems) == ["contradictory-instructions"]


def test_must_and_must_not_on_the_same_phrase_contradict():
    configuration = parse_agent_configuration(
        {
            "instructions": {
                "text": "- Must restart the server after a config change.\n"
                "- Must not restart the server after a config change."
            }
        }
    )
    problems = lint_source_configuration(configuration)
    assert rule_names(problems) == ["contradictory-instructions"]


def test_same_polarity_repetition_is_not_a_contradiction():
    configuration = parse_agent_configuration(
        {
            "instructions": {
                "text": "Always run the tests.\nAlways run the tests before committing."
            }
        }
    )
    assert lint_source_configuration(configuration) == ()


def test_freshly_compiled_files_have_no_drift(tmp_path):
    compiled_files = compile_configuration(CLEAN_CONFIGURATION)
    write_compiled_files(compiled_files, tmp_path)
    assert find_drift_problems(compiled_files, tmp_path) == ()
    assert lint_configuration(CLEAN_CONFIGURATION, output_directory=tmp_path) == ()


def test_a_hand_edited_generated_file_is_drift(tmp_path):
    compiled_files = compile_configuration(CLEAN_CONFIGURATION)
    write_compiled_files(compiled_files, tmp_path)
    drifted_path = tmp_path / "CLAUDE.md"
    drifted_path.write_text(
        drifted_path.read_text(encoding="utf-8") + "\nA hand edit.\n",
        encoding="utf-8",
    )
    problems = find_drift_problems(compiled_files, tmp_path)
    assert rule_names(problems) == ["drifted-generated-file"]
    assert problems[0].relative_path == "CLAUDE.md"


def test_a_missing_generated_file_is_reported(tmp_path):
    compiled_files = compile_configuration(CLEAN_CONFIGURATION)
    problems = find_drift_problems(compiled_files, tmp_path)
    # One problem per distinct generated path: Codex and OpenCode both
    # generate AGENTS.md, and the shared file is reported once.
    distinct_paths = {compiled_file.relative_path for compiled_file in compiled_files}
    assert len(problems) == len(distinct_paths)
    assert {problem.relative_path for problem in problems} == distinct_paths
    assert {problem.rule_name for problem in problems} == {"missing-generated-file"}
