"""Structural tests for the GitHub Action definition.

The action itself runs only inside GitHub Actions (the self-test
workflow in .github/workflows/action-self-test.yml exercises it end to
end there); these tests pin the action's public contract — its inputs
and the check command it runs — so an accidental edit cannot silently
change what users depend on. They read the YAML as text on purpose:
the project has no YAML dependency, and the action's contract is its
input names and step commands.
"""

from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
ACTION_DEFINITION_TEXT = (REPOSITORY_ROOT / "action.yml").read_text(encoding="utf-8")
SELF_TEST_WORKFLOW_TEXT = (
    REPOSITORY_ROOT / ".github" / "workflows" / "action-self-test.yml"
).read_text(encoding="utf-8")
EXAMPLE_WORKFLOW_TEXT = (REPOSITORY_ROOT / "examples" / "check_workflow.yml").read_text(
    encoding="utf-8"
)

EXPECTED_INPUT_NAMES = [
    "source-path",
    "output-directory",
    "targets",
    "python-version",
]


def test_action_is_a_composite_action() -> None:
    assert 'using: "composite"' in ACTION_DEFINITION_TEXT


def test_action_declares_every_documented_input() -> None:
    for input_name in EXPECTED_INPUT_NAMES:
        assert f"  {input_name}:" in ACTION_DEFINITION_TEXT


def test_action_installs_the_compiler_from_its_own_checkout() -> None:
    # Installing from github.action_path means the compiler version a
    # workflow runs is exactly the action ref the user pinned.
    assert 'pip install "${{ github.action_path }}"' in ACTION_DEFINITION_TEXT


def test_action_runs_one_check_with_the_source_and_output_inputs() -> None:
    assert (
        'check --source "${SOURCE_PATH}" --output-directory "${OUTPUT_DIRECTORY}"'
        in ACTION_DEFINITION_TEXT
    )
    assert 'agent-config-compiler "${check_arguments[@]}"' in ACTION_DEFINITION_TEXT


def test_action_supports_the_targets_input() -> None:
    assert 'check_arguments+=(--target "${target_name}")' in ACTION_DEFINITION_TEXT


def test_self_test_workflow_checks_clean_and_drifted_files_through_the_action() -> None:
    assert SELF_TEST_WORKFLOW_TEXT.count("uses: ./") == 2
    assert "examples/agent.toml" in SELF_TEST_WORKFLOW_TEXT
    assert "AGENTS.md" in SELF_TEST_WORKFLOW_TEXT


def test_example_workflow_shows_the_published_action_reference() -> None:
    assert (
        "uses: saiprasadveluru139/agent-config-compiler@v0.2.0"
        in EXAMPLE_WORKFLOW_TEXT
    )
