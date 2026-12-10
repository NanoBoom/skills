# Harnesses

Every plugin has one source, `plugins/<plugin>/`, in the Claude Code plugin
format. Claude Code loads it directly. For **Codex**, **Pi**, and
**Antigravity (AGY)**, adapters in `tools/adapters/` emit harness-native trees
into the gitignored `build/<harness>/`, and `make install-<harness>` installs
them for the user or into a specific project.

## Components

| Component | Claude Code (source) | Codex | Pi | Antigravity (AGY) |
|-----------|----------------------|-------|----|-------------------|
| Install route | plugin marketplace / `--plugin-dir` | `make install-codex` | `make install-pi` | `make install-agy` |
| User root | Claude settings | `$CODEX_HOME` or `~/.codex` | `$PI_CODING_AGENT_DIR` or `~/.pi/agent` | `$AGY_CONFIG_DIR` or `~/.gemini/config` |
| Project root | `.claude/settings.json` | `<project>/.codex` | `<project>/.pi` | `<project>/.agents` |
| Skills | `skills/<name>/` | local Codex plugin (split > 8000 bytes) | `skills/<name>/` | `skills/<name>/` |
| Agents | `agents/<name>.md` (`<plugin>:<agent>`) | `agents/<plugin>__<agent>.toml` | `agents/<plugin>__<agent>.md` | `agents/<plugin>__<agent>.md` |
| Model | `model:` alias | mapped to GPT (or omitted for `inherit`) | mapped to `anthropic/...` (or omitted) | mapped to `pro`/`inherit`/`flash` (or omitted) |
| Read-only agents | `disallowedTools` | `sandbox_mode = "read-only"` | `tools: read, grep, find, ls, bash` | `mode: read-only` |
| Commands | `commands/<name>.md` | skill `<name>` | `prompts/<name>.md` | skill `<name>` |
| Native hooks / MCP / rules | `hooks/hooks.json`, `.mcp.json` | `harness/codex/` (user install only) | `harness/pi/extensions/` | `harness/agy/` -> `plugins/<plugin>/` |

## Generated names

Outside Claude Code, every agent is named `<plugin>__<agent>` (for example
`dev__architect-planner`), and every generated skill/command Markdown file has
`<plugin>:<agent>` rewritten to `<plugin>__<agent>`. `tools/validate.py` fails
if any generated copy still contains an unrewritten Claude Code agent dispatch.

## Antigravity (AGY) details

`make install-agy` generates `build/agy/<plugin>/`:
- `skills/<skill>/` -> installed into `<root>/skills/` (commands in `commands/` also become skills here).
- `agents/<plugin>__<agent>.md` -> installed into `<root>/agents/` with frontmatter `name`, `description`, `mode` (`read-only` or `workspace-write`), and optional `model`. Orchestrator skills load these when invoking `define_subagent` / `invoke_subagent`.
- `plugins/<plugin>/` -> emitted only when `harness/agy/` exists (holding native AGY `hooks.json`, `mcp_config.json`, or `rules/AGENTS.md`). A minimal `plugin.json` is generated alongside it, and `skills/` is intentionally omitted inside `plugins/<plugin>/` so AGY never discovers a skill twice.

`ONLY=skills|agents|plugins` installs a single artifact kind. `PROJECT=/abs/path` installs into `<project>/.agents/`.

## Install options

`make install-codex`, `make install-pi`, and `make install-agy` share:

| Variable | Effect |
|----------|--------|
| `PLUGINS=a,b` | Only these plugins (default: all plugins in `.claude-plugin/marketplace.json`) |
| `PROJECT=/abs/path` | Install into `<path>/.codex`, `<path>/.pi`, or `<path>/.agents` |
| `ONLY=kind` | Single artifact kind for that harness |
| `COPY=1` | Copy real files instead of symlinking into `build/` (recorded in `.nanoboom-install.json`) |
| `FORCE=1` | Replace symlinks that point into another checkout |
