# agent-config-compiler

One source of truth for AI coding-agent configuration. Write a single
`agent.toml` describing your MCP servers and your shared instruction text,
and compile it to the formats Claude Code, Cursor, VS Code and Codex each
expect — instead of keeping three or four hand-copied files in sync.

A `check` command lints the compiled output: it fails when a generated file
has drifted from the source, when a secret value is written literally instead
of as an environment-variable reference, when an instruction file grows past
a size limit, or when two instruction lines contradict each other.

Full documentation is being written alongside the first release.
