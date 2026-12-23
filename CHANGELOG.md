# Changelog

All notable changes to this project are documented here. The format is
based on Keep a Changelog, and this project follows semantic versioning.

## [Unreleased]

### Fixed

- Requesting the same target more than once (for example
  `--target codex --target codex` on the command line, or a repeated
  name passed to `compile_configuration` / `resolve_target_names`)
  is now a setup error, matching the source file's own `targets`
  list, which already rejected duplicates. Previously the duplicated
  target's files were compiled and written twice.
- The README install section no longer says the package is not on
  PyPI yet; `pip install agent-config-compiler` installs the
  published 1.0.0 release.

## [1.0.0] - 2026-12-11

### Changed

- Stability declaration, with no behaviour change from 0.3.0. The
  following are the stable 1.x surface, changed only in a major
  release: the `agent.toml` source format (project, instructions,
  limits, targets and server definitions, with strict unknown-key
  validation), the six compiled targets and their file layouts
  (Claude Code, Cursor, VS Code, Codex, Gemini CLI and OpenCode,
  including OpenCode's `{env:NAME}` reference translation and the
  shared Codex/OpenCode `AGENTS.md`), the `${env:NAME}` secret
  reference rule (references are copied literally and never resolved),
  the linter's four rule families (drift, literal secrets and
  malformed references, oversized instruction files, contradictory
  directives), the `compile` and `check` commands with their 0/1/2
  exit codes, the Python library API, and the GitHub Action's inputs
  (`source-path`, `output-directory`, `targets`, `python-version`).
- The GitHub Action reference in the README, the example workflow and
  the structural tests now points at `@v1.0.0`.
- Development Status classifier moves from Alpha to Beta.

[1.0.0]: https://github.com/saiprasadveluru139/agent-config-compiler/releases/tag/v1.0.0

## [0.3.0] - 2026-12-11

### Added

- Two targets, completing the six-client set the project set out to
  cover, each verified against the client's own documentation before
  it was built:
  - `gemini` — Gemini CLI: MCP servers under `mcpServers` in
    `.gemini/settings.json` (the same command/args/env entry shape as
    Claude Code), instructions in `GEMINI.md`.
  - `opencode` — OpenCode: `opencode.json` with servers nested under
    `mcp.servers`, each `type: "local"` with the executable and its
    arguments as one `command` array and environment variables under
    `environment`. A source `${env:NAME}` secret reference is rendered
    in OpenCode's own `{env:NAME}` syntax, which is the form OpenCode
    expands. Instructions go to the project-root `AGENTS.md`, the file
    OpenCode reads — the same file the Codex target writes, with
    identical contents when both targets are selected.
- The bundled example now compiles for all six targets.

[0.3.0]: https://github.com/saiprasadveluru139/agent-config-compiler/releases/tag/v0.3.0

## [0.2.0] - 2026-12-11

### Added

- A GitHub Action wrapper for the `check` command: the repository is a
  composite action (`uses: saiprasadveluru139/agent-config-compiler@v0.2.0`
  with `source-path`, `output-directory`, an optional comma-separated
  `targets` list, and `python-version`). The action installs the
  compiler from its own checkout, so the version that runs the check is
  exactly the action ref pinned in the workflow. A self-test workflow
  runs the action against a fresh compile of the bundled example
  (passes) and against a hand-edited generated file (fails on drift) on
  every push, and `examples/check_workflow.yml` is a copy-ready
  workflow. The action's step logic was also simulated locally in both
  selection modes before release (clean exit 0, drift exit 1).

[0.2.0]: https://github.com/saiprasadveluru139/agent-config-compiler/releases/tag/v0.2.0

## [0.1.0] - 2026-12-11

### Added

- The `agent.toml` source format (parsed with the standard library, no
  dependencies): project name, shared instruction text, an instruction
  size limit, an optional target list, and MCP server definitions with
  environment variables. Unknown keys at any level are errors — including
  a top-level key written after a `[section]` header, which TOML assigns
  to that section and which therefore fails loudly instead of being
  silently dropped.
- The compiler: one source rendered to four client formats — Claude Code
  (`.mcp.json` + `CLAUDE.md`), Cursor (`.cursor/mcp.json` +
  `.cursorrules`), VS Code (`.vscode/mcp.json` +
  `.github/copilot-instructions.md`) and Codex (`.codex/config.toml` +
  `AGENTS.md`). Compilation is deterministic: the same source always
  produces byte-identical files.
- Secret references: environment values of the form `${env:NAME}` are
  copied into generated files literally and never resolved by the tool,
  so a secret value never lands in a generated file.
- The linter, with four rule families: literal secret values and
  malformed secret references (a secret name must be the whole variable
  name or a whole trailing segment, so `TOKEN_LIMIT` is not flagged),
  oversized instruction files, contradictory always/never and
  must/must-not directives on the same phrase, and drift — a generated
  file that is missing or differs from a fresh compile.
- The `agent-config-compiler` CLI with `compile` (lint, then write;
  refuses to write when the source has lint problems) and `check`
  (lint plus drift, for CI) commands and 0/1/2 exit codes, plus a
  runnable example (`examples/agent.toml`) and demo script.

[0.1.0]: https://github.com/saiprasadveluru139/agent-config-compiler/releases/tag/v0.1.0
