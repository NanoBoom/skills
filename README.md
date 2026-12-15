# NanoBoom Skills Marketplace

Personal skills and multi-agent workflow plugins for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

[中文文档](./README.zh-CN.md) · [Harness Reference](./docs/harnesses.md) · [Practical Guide](./docs/practical-guide.md)

Every plugin lives under `plugins/<name>/` in the Claude Code plugin format as the single source of truth. Adapters in `tools/adapters/` generate native trees for Codex, Pi, and AGY, and `make install-<harness>` installs them for the user or into a specific project.

## Plugins

### `dev` ([plugins/dev/README.md](./plugins/dev/README.md))

V2 guardrail-enforced, clean-context multi-subagent software engineering workflow combining objective risk-tiering (Tier 0/1/2), 3 orthogonal roles (`architect`, `builder`, `adversary`), Executable Specs, Wish Escalation, subtraction-first fixing with a 2-round circuit breaker, dual-blocking executable adversarial verification & itemized Occam ablation, and an Executable Wishful-Empirical engine.

| Skill | Description |
|-------|-------------|
| `/dev:dev-orchestrator` | V2 guardrail-enforced multi-subagent orchestrator (Tier 0/1/2 fast/slow lanes, Wish Escalation, parallel Tier 2 build + adversarial tests, 2-round circuit breaker) with bundled universal `scripts/verify-slice.sh` (anti-cheat, reverse-dep tests, path-driven `--real-infra`, `--strict`, `--mutate`) |
| `/dev:wishful-empirical` | Executable Wishful Programming & Empirical Verification engine (`Wish -> Fitness Harness -> dual-hypothesis worktrees -> auto rollback`, virtual-clock/fuzz/mutation/statistical arsenal, Ratchet-to-Harness, and micro-benchmark Harness Pruning) |

**Agents (`plugins/dev/agents/`)**: `architect` (read-only), `builder` (writable), `adversary` (test-write, `--test-only`).

## Installation

| Harness | Route | Skills | Agents | Native hooks / MCP / rules |
|---------|-------|--------|--------|----------------------------|
| **Claude Code** | Plugin marketplace or `--plugin-dir` | yes | yes (`dev:<agent>`) | yes (`hooks/`, `.mcp.json`) |
| **Codex** | `make install-codex` | yes (auto-split >8 KB) | yes (`dev__<agent>.toml`) | `harness/codex/` (user install) |
| **Pi** | `make install-pi` | yes | yes (`dev__<agent>.md` via Pi `subagent` ext) | `harness/pi/extensions/` |
| **Antigravity (AGY)** | `make install-agy` | yes | yes (`dev__<agent>.md`) | `harness/agy/` |
| **Any Agent Skills harness** | `npx skills add` | yes | no | no |

### Claude Code

```bash
claude plugin marketplace add NanoBoom/skills
claude plugin install dev@nanoboom --scope user
# Or test locally for one session:
claude --plugin-dir /path/to/skills/plugins/dev
```

### Codex, Pi, and Antigravity (AGY)

Requires [`uv`](https://docs.astral.sh/uv/) and `make`:

```bash
# User-level install (all plugins, or PLUGINS=dev)
make install-codex
make install-pi
make install-agy

# Project-level install (symlink by default, or COPY=1 to commit into target repo)
make install-codex PROJECT=/abs/path/to/app PLUGINS=dev COPY=1
make install-pi    PROJECT=/abs/path/to/app PLUGINS=dev COPY=1
make install-agy   PROJECT=/abs/path/to/app PLUGINS=dev COPY=1

# Uninstall
make uninstall-codex [PROJECT=/abs/path/to/app]
make uninstall-pi    [PROJECT=/abs/path/to/app]
make uninstall-agy   [PROJECT=/abs/path/to/app]
```

## Maintainer checks

```bash
make generate   # build/{codex,pi,agy}
make check      # validate + pytest + ruff
```
