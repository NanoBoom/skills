# Contributor contract

This repository is the `nanoboom` skills marketplace. Every plugin lives under
`plugins/<name>/` in the Claude Code plugin format, and Python adapters under
`tools/adapters/` generate native trees for **Codex**, **Pi**, and
**Antigravity (AGY)**. `CLAUDE.md` is a symlink to this file.

See [ADR 0002](./.agents/adr/0002-plugins-directory-and-harness-adapters.md) and
[docs/harnesses.md](./docs/harnesses.md) for the multi-harness architecture.

## Layout

```text
plugins/<plugin>/                source of truth, Claude Code plugin format
  .claude-plugin/plugin.json     hand-written manifest (no `skills` array)
  skills/<skill>/SKILL.md        plus references/, scripts/
  agents/<agent>.md              clean-context subagent roles
  commands/<command>.md          optional slash commands
  hooks/hooks.json               Claude Code hooks (optional)
  .mcp.json                      Claude Code MCP servers (optional)
  harness/codex/                 Codex native hooks & MCP servers (optional)
  harness/pi/extensions/         Pi native TypeScript/JS extensions (optional)
  harness/agy/                   Antigravity native hooks.json, mcp_config.json, rules/ (optional)
  README.md
.claude-plugin/marketplace.json  hand-written; one entry per plugin
skills.sh.json                   Agent Skills groupings for `npx skills`
tools/                           Python adapters (codex, pi, agy), generate, validate, install
docs/harnesses.md                what each harness gets and where it installs
docs/practical-guide.md          hands-on usage guide for plugins/dev
```

`make generate` writes generated artifacts into the gitignored `build/codex/`,
`build/pi/`, and `build/agy/`. Nothing generated is committed. Never edit a
generated file; edit the source under `plugins/` and run `make generate`.

## Invariants

- **Plugin names equal directory names.** Skills dispatch agents as `<plugin>:<agent>`; adapters rewrite them to `<plugin>__<agent>`.
- **No `skills` array in `plugin.json`.** Claude Code discovers `skills/`.
- **Skill names are unique across plugins.** All harnesses install skills by bare name.
- **No `${CLAUDE_PLUGIN_ROOT}/` in a skill.** Name "this skill's directory" instead; only hooks may use `${CLAUDE_PLUGIN_ROOT}`.
- **Every promoted skill** is linked in `plugins/<plugin>/README.md`, listed in top-level `README.md`, and grouped in `skills.sh.json`.
- **Versions agree** between `plugins/<plugin>/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`.
- **`harness/` is copied unread.** Only `codex`, `pi`, and `agy` directories are allowed under `harness/`.

`tools/validate.py` enforces all invariants and checks every generated harness in a temporary directory.

## Verification

```bash
make generate   # write build/{codex,pi,agy}
make check      # validate + pytest + ruff
```
