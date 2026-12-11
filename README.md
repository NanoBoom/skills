# NanoBoom Skills Marketplace

Personal skills and multi-agent workflow plugins for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

[中文文档](./README.zh-CN.md) · [Harness Reference](./docs/harnesses.md) · [Practical Guide](./docs/practical-guide.md)

Every plugin lives under `plugins/<name>/` in the Claude Code plugin format as the single source of truth. Adapters in `tools/adapters/` generate native trees for Codex, Pi, and AGY, and `make install-<harness>` installs them for the user or into a specific project.

## Plugins

### `dev` ([plugins/dev/README.md](./plugins/dev/README.md))

Dynamic-planning, guardrail-enforced, clean-context multi-subagent software engineering workflow combining 5 hard guardrails with composable capabilities: first-principles Micro-Spec planning, Red-Green TDD vertical slicing, blind invariant and Occam's Razor ablation review, subtraction-first fixing with a 2-round circuit breaker, independent `>= 90%` empirical QA (property tests + mutation spot-checks), and Wishful Programming (`@poteto`) playbooks.

| Skill | Description |
|-------|-------------|
| `/dev:dev-orchestrator` | Dynamic-planning, guardrail-enforced multi-subagent orchestrator (dynamically composes sharpening, probing, planning, TDD, blind review/ablation, subtraction fixing, and `>= 90%` empirical QA) with bundled `scripts/verify-slice.sh` |
| `/dev:wishful-empirical` | Wishful Programming & Empirical Verification toolkit (`Reframe`/`Sharpen`/`In-Your-Own-Words`, `100x faster`, `delete half`, `turn every bug into a property test`, `find all implicit invariants`, `be empirical`, `prove empirically`, blind A/B/C rule ablation) |

**Agents (`plugins/dev/agents/`)**: `architect-planner` (read-only), `vertical-implementer`, `invariant-hunter` (read-only), `ablation-critic` (read-only), `surgical-fixer`, `empirical-qa`.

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
