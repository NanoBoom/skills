# NanoBoom Skills Marketplace

Personal skills and multi-agent workflow plugins for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

[中文文档](./README.zh-CN.md) · [Harness Reference](./docs/harnesses.md) · [Practical Guide](./docs/practical-guide.md)

Every plugin lives under `plugins/<name>/` in the Claude Code plugin format as the single source of truth. Adapters in `tools/adapters/` generate native trees for Codex, Pi, and AGY, and `make install-<harness>` installs them for the user or into a specific project.

## Plugins

### `dev` ([plugins/dev/README.md](./plugins/dev/README.md))

V3 dynamic, risk-floored multi-subagent software engineering workflow combining 3 permission-orthogonal roles (`builder`, `critic`, `verifier`), asymmetric risk-triggered blind review, three-layer workspace integrity (`--snapshot-save`/`--snapshot-check`), subtraction-first bounded remediation (2-round structural circuit breaker), deterministic Gate G verification, and an orthogonal Wishful-Empirical engine.

| Skill | Description |
|-------|-------------|
| `/dev:dev-orchestrator` | V3 dynamic risk-floored multi-subagent orchestrator (post-evidence capability activation, isolated blind review & ablation, 2-round structural circuit breaker) with bundled `scripts/verify-slice.sh` (Gate G: workspace snapshots, anti-cheat, project-first verification, Go reverse-dep `-race`, honest `--real-infra`, diff-scoped `--mutate`) |
| `/dev:wishful-empirical` | Orthogonal Executable Wishful Programming & Empirical Verification engine (`Wish -> Fitness Harness -> isolated worktree hypotheses`, virtual-clock/fuzz/mutation/statistical arsenal, Ratchet-to-Harness, and stratified + continuous-evolution Harness Pruning) |

**Agents (`plugins/dev/agents/`)**: `builder` (`workspace-write`), `critic` (`read-only`, `--expect no-changes`), `verifier` (`test-write`, `--expect test-only`).

### Usage Examples (`dev`)

#### Everyday Delivery (dev-orchestrator)

- **Local fix or mechanical refactor (fast default floor)**:
  > *"Rename `fmt_money` to `format_currency` across the repo and fix negative half-cent rounding. Write a failing test first, implement minimally, and pass `verify-slice.sh`."*
- **High-risk feature or contract change (risk-triggered blind review)**:
  > *"Implement timestamped v2 webhook signatures with v1 backward compatibility. Build with TDD, run a clean-context read-only `critic` blind review on the diff, and invoke `verifier` if any concurrency or anti-replay invariant needs executable probes."*

#### Wishful Programming & Empirical Verification (wishful-empirical)

Raise the goal high enough to force a fundamentally better approach, and encode acceptance as a falsifiable check (proving a physical bound or delivering the first counterexample is a first-class result):

- **10x / 100x faster (Fitness Harness + competing worktrees)**:
  > *"Try to make `process_events` 10x–100x faster while keeping outputs strictly identical. Build a single-command Fitness Harness (equivalence check + multi-run `benchstat`/`hyperfine`), test competing hypotheses in isolated `git worktree`s, discard non-significant worktrees, and deliver repeatable stats or the proven physical lower bound."*
- **Delete half without breaking anything (`delete half`)**:
  > *"Try to cut handwritten production code in `src/rules/` roughly in half without breaking any v1/v2 payload behavior or error semantics. Inventory callers and edge cases, unify duplicate paths, verify fixture equivalence, and run a parallel subtraction `critic` audit."*
- **Turn recurring bugs into property / virtual-clock tests**:
  > *"Mine recent fixes in `src/ledger/` and promote recurring concurrency and boundary bugs into deterministic virtual-clock tests (`testing/synctest` / fake timers / `freezegun`) or fuzz/property tests, then run `verify-slice.sh --mutate` to kill weak assertions."*
- **Sharpen ambiguous intent (`i lack the vocabulary`)**:
  > *"I lack the vocabulary for this problem: I like `[example A]` and dislike `[example B]`. Reframe it with 8–12 domain terms, sharpen it into a falsifiable brief, and restate it with 1 satisfying example and 1 near-miss counterexample before writing any code."*
- **Empirical root-cause & high-leverage wishes (`be empirical` / `prove empirically`)**:
  > *"We have an intermittent race/migration bug — don't patch yet. List competing hypotheses, run the cheapest distinguishing experiment, and deliver the first replayable counterexample (or prove crash-recovery / double-migration idempotency / illegal-state unrepresentability)."*

See [docs/practical-guide.md](./docs/practical-guide.md) for the full operator checklist and project overlays (`.agents/project-invariants.md`, `.agents/verify-project.sh`, `.agents/real-infra-paths`).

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
