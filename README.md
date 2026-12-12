# agent-config-compiler

One source of truth for AI coding-agent configuration.

A team using more than one coding agent keeps the same facts in three or
four places: an MCP server list in `.mcp.json` for Claude Code, another in
`.cursor/mcp.json` for Cursor, a third dialect in `.vscode/mcp.json`, a
TOML table for Codex — plus the same house rules copied into `CLAUDE.md`,
`.cursorrules`, `AGENTS.md` and `.github/copilot-instructions.md`. The
copies drift within days, and each client fails silently in its own way
when its copy goes stale.

`agent-config-compiler` keeps those facts once, in a single `agent.toml`,
and compiles them to every client's format. A `check` command — built for
CI — fails when a generated file has drifted from the source, when a
secret value is written literally instead of as an environment reference,
when an instruction file grows past a size limit, or when two instruction
lines contradict each other.

## Install

```bash
pip install agent-config-compiler   # not on PyPI yet
pip install git+https://github.com/saiprasadveluru139/agent-config-compiler
```

Requires Python 3.11 or later. There are no runtime dependencies; the
source file is parsed with the standard library's TOML reader.

## Quickstart

Write `agent.toml` in your project root:

```toml
targets = ["claude-code", "cursor", "vscode", "codex", "gemini", "opencode"]

[project]
name = "my-project"

[instructions]
text = '''
Always run the test suite before committing.
Never edit a generated file by hand; edit agent.toml and recompile.
'''

[[servers]]
name = "filesystem"
command = "npx"
args = ["-y", "@modelcontextprotocol/server-filesystem", "."]

[servers.environment_variables]
PROJECT_ROOT = "."
FILESYSTEM_API_TOKEN = "${env:FILESYSTEM_API_TOKEN}"
```

(`targets` is a top-level key, so in TOML it goes before the first
`[section]` header. Omit it to compile for every client.)

Then:

```bash
agent-config-compiler compile   # writes the files below
agent-config-compiler check     # exit 0: no lint problems, no drift
```

`compile` produces, per selected target:

| Target      | MCP configuration        | Instruction file                    |
| ----------- | ------------------------ | ----------------------------------- |
| claude-code | `.mcp.json`              | `CLAUDE.md`                         |
| cursor      | `.cursor/mcp.json`       | `.cursorrules`                      |
| vscode      | `.vscode/mcp.json`       | `.github/copilot-instructions.md`   |
| codex       | `.codex/config.toml`     | `AGENTS.md`                         |
| gemini      | `.gemini/settings.json`  | `GEMINI.md`                         |
| opencode    | `opencode.json`          | `AGENTS.md`                         |

The dialects differ the way the clients differ: Claude Code, Cursor and
Gemini CLI read a top-level `mcpServers` map (Gemini's lives inside its
`.gemini/settings.json`), VS Code reads `servers`, Codex reads
`[mcp_servers.<name>]` TOML tables, and OpenCode nests its servers under
`mcp.servers` in `opencode.json`, each as `type: "local"` with the
executable and its arguments as one `command` array and environment
variables under `environment` — where a secret reference is written in
OpenCode's own `{env:NAME}` syntax, so the compiler translates a source
`${env:NAME}` reference for that target instead of copying it. Codex
and OpenCode both read the project-root `AGENTS.md`, so selecting both
writes that one file with the same contents. Instruction files carry a
generated-file header naming the source; JSON files cannot hold comments,
so they are kept byte-exact compiler output instead, which is what the
drift check compares.

Useful options on both commands: `--source <path>` (default `agent.toml`),
`--output-directory <path>` (default the current directory), and
`--target <name>` (repeatable; overrides the source file's target list).

Exit codes: `0` success, `1` lint problems or drift found, `2` setup
error (unreadable or invalid source, unknown target).

## Secrets are references, never values

An environment value is either a plain value (`PROJECT_ROOT = "."`) or a
single secret reference, `${env:VARIABLE_NAME}`. References are copied
into the generated files literally — the compiler never reads your
environment and never sees a secret value; each client resolves the
reference itself when it starts the server. The linter enforces the
split: a variable whose name is a secret name, or ends with one as a
whole trailing segment (`FILESYSTEM_API_TOKEN`, `database_password` —
but not `TOKEN_LIMIT`, which is a count), must hold a reference, and any
value that looks like a reference must be a complete one.

## What check catches

- **Drift** — a generated file that is missing, or differs by one byte
  from a fresh compile (a hand edit, or a source change nobody
  recompiled). Compilation is deterministic, so byte equality is a fair
  test.
- **Literal secrets and malformed references**, as above.
- **Oversized instruction files** — the rendered instruction file
  (header plus your text) must fit `[limits] maximum_instruction_lines`
  (default 300). Root instruction files are loaded into every session,
  so their size is a recurring cost.
- **Contradictory instructions** — two lines giving the same directive
  opposite polarity: "always run the tests" against "never run the
  tests", or "must restart the server" against "must not restart the
  server". An agent told both follows whichever it read last.

`compile` runs the source-level rules too and refuses to write anything
while they fail.

## GitHub Action

The check is also a GitHub Action, so the CI step is one `uses:` line —
the action installs the compiler from the ref you pin, so the version
that checks is the version you chose:

```yaml
- uses: saiprasadveluru139/agent-config-compiler@v1.0.0
  with:
    source-path: agent.toml      # default: agent.toml
    output-directory: .          # default: .
    # targets: "claude-code,codex"   # optional; default: the source's list
```

`examples/check_workflow.yml` is a complete workflow to copy into
`.github/workflows/`. The job fails with the same problems and exit
code as a local `check`.

## Library use

```python
from agent_config_compiler.source_configuration import load_agent_configuration
from agent_config_compiler.compiler import compile_configuration, write_compiled_files
from agent_config_compiler.linter import lint_configuration

configuration = load_agent_configuration("agent.toml")
problems = lint_configuration(configuration, output_directory=".")
compiled_files = compile_configuration(configuration)
write_compiled_files(compiled_files, ".")
```

## Demo

`examples/agent.toml` is a complete example source, and
`examples/demo_compile_and_check.py` compiles it into a temporary
directory, verifies the check passes, then hand-edits `AGENTS.md` and
verifies the check fails with a drift problem naming that file:

```bash
python examples/demo_compile_and_check.py
```

## Stability

Version 1.0.0 is a stability declaration: no behaviour changed from
0.3.0. The stable 1.x surface — changed only in a major release — is
the `agent.toml` source format, the six compiled targets and their
file layouts (including OpenCode's `{env:NAME}` reference translation
and the shared Codex/OpenCode `AGENTS.md`), the `${env:NAME}` secret
reference rule, the linter's four rule families, the `compile` and
`check` commands with their 0/1/2 exit codes, the Python library API,
and the GitHub Action's inputs. Per-target instruction overrides
remain a possible post-1.0 feature, not part of the 1.x surface.

## Honest limitations

- Six clients, at the layouts their documentation describes today;
  client configuration formats change, and a target is only as current
  as its last check against those docs.
- The contradiction rule reads plain always/never and must/must-not
  directives. It will not catch a contradiction phrased any other way,
  and it is a lint, not a proof that a rulebook is consistent.
- The size limit counts lines, not tokens; clients tokenise differently.
- Environment references are passed through for the client to resolve.
  A client that does not expand `${env:...}` in a given field will hand
  the literal text to the server — check your client's documentation
  for the fields you use.

## Development

```bash
pip install -e ".[dev]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).
Released under the MIT License.
