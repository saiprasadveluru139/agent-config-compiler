# Changelog

All notable changes to this project are documented here. The format is
based on Keep a Changelog, and this project follows semantic versioning.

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
