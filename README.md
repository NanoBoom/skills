# NanoBoom Skills Marketplace

Personal skills and multi-agent workflow plugins for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

[中文文档](./README.zh-CN.md) · [Harness Reference](./docs/harnesses.md) · [Practical Guide](./docs/practical-guide.md) · [Scenario Guidelines](./docs/scenario-guidelines.md)

Every plugin lives under `plugins/<name>/` in the Claude Code plugin format as the single source of truth. Adapters in `tools/adapters/` generate native trees for Codex, Pi, and AGY, and `make install-<harness>` installs them for the user or into a specific project.

## Plugins

### `dev` ([plugins/dev/README.md](./plugins/dev/README.md))

V4 full-lifecycle, risk-floored multi-agent software engineering workflow uniting **16 self-contained skills**, **3 permission-orthogonal roles** (`builder`, `critic`, `verifier`), three-layer workspace snapshot integrity (`--snapshot-save`/`--snapshot-check`), subtraction-first bounded remediation (2-round structural circuit breaker), dynamic L1/L2/L3 execution routing (delegating L2/L3 to `rodeo-mesh` with native `git worktree` fallback), and deterministic Gate G verification (`scripts/verify-slice.sh`).

| Skill | Stage | Description |
|-------|-------|-------------|
| `/dev:dev-orchestrator` | Core | V4 dynamic risk-floored multi-agent orchestrator uniting lifecycle playbooks, backend-agnostic L1/L2/L3 routing, blind review & ablation, 2-round structural circuit breaker, and bundled `scripts/verify-slice.sh` (Gate G) |
| `/dev:wishful-empirical` | Core | Orthogonal Executable Wishful Programming & Empirical Verification engine (`Wish -> Fitness Harness -> isolated worktree hypotheses`, virtual-clock/fuzz/mutation/statistical arsenal, and Harness Pruning) |
| `/dev:in-your-own-words` | 01 Clarify | Restate goals, assumptions, and satisfying/near-miss examples in plain language before acting |
| `/dev:reframe` | 01 Clarify | Teach 8–12 ranked domain terms, neighboring-field analogies, and rewrite vague descriptions |
| `/dev:sharpen` | 01 Clarify | Deepen a task (rawest material, specialist methods, independent check) and rewrite the prompt |
| `/dev:grilling` | 01 Clarify | Round-based design-tree interview across the decision frontier while looking up repo facts directly |
| `/dev:to-spec` | 02 Plan | Synthesize a formal spec with locked public test seams (local `.agents/specs/` or issue tracker) |
| `/dev:to-tickets` | 02 Plan | Split work into tracer-bullet vertical-slice tickets with blocking edges (or expand–contract batches) |
| `/dev:tdd` | 03 Build & Verify | Vertical-slice seam TDD (Red → Green separated from post-green refactor, boundary-only mocks, deep-seam vocabulary) |
| `/dev:create-verification-skill` | 03 Build & Verify | Generate and prove a project-local `verify-<app>` real-app verification skill with feature map and surviving artifacts |
| `/dev:handoff` | 04 Collaborate | Write a redacted, timestamped handoff note to OS temp dir with artifact links and suggested `/dev:<skill>` picks |
| `/dev:bro` | 04 Collaborate | Restate the last message plainly with zero jargon or fluff |
| `/dev:improve-codebase-architecture` | 05 Evolve | YAGNI-scoped module-deepening scan rendered as a visual HTML report, then `/dev:grilling` |
| `/dev:retro` | 05 Evolve | Session retrospective across 7 friction categories, routing mechanical checks vs. `dev:critic` standards |
| `/dev:correct` | 05 Evolve | Fix recurring error classes at the highest level (architecture → types/lint/CI → tests → docs last) |
| `/dev:no-prose` | 05 Evolve | Replace enforceable agent-facing prose with checks and prune survivors via blinded ablation eval |

**Agents (`plugins/dev/agents/`)**: `builder` (`workspace-write`, vertical-slice seam TDD), `critic` (`read-only`, `--expect no-changes`, blind review + test quality + ablation + boundary design + exploration), `verifier` (`test-write`, `--expect test-only`, adversarial/virtual-clock/fuzz probes + `verify-<app>` + `--mutate`).

### `rodeo-mesh` ([plugins/rodeo-mesh/README.md](./plugins/rodeo-mesh/README.md))

Standalone, domain-agnostic **Supervised Multi-Agent Collaboration Runtime** built on `rodeo` and `herdr-core` (`hc`), decoupling multi-agent execution and peer communication from `plugins/dev`.

| Skill | Stage | Description |
|-------|-------|-------------|
| `/rodeo-mesh:rodeo-mesh` | Runtime | Dynamic L1 (subagent) → L2 (`rodeo` tab, no split) → L3 (`rodeo` worktree) routing, zero-blackboard `hc label` roster, pure Mailbox peer messaging (`hc send`/`hc put`) with ACL/blind-barrier/hop guards, and uniform bypass launch for `agy`/`codex`/`claude`/`pi` via `scripts/rodeo-mesh.py` |

### Recommended Combos

- **Fast local fix / bug**: (`/dev:in-your-own-words`) → `/dev:tdd` via `dev:builder` → `verify-slice.sh` → (`/dev:correct` if recurring).
- **Complex feature / high-risk change**: (`/dev:reframe` → `/dev:sharpen` → `/dev:grilling`) → `/dev:to-spec` → `/dev:to-tickets` → (L1/L2/L3 multi-agent execution via `/rodeo-mesh:rodeo-mesh`) → per-slice `dev:builder` (`/dev:tdd`) → blind `dev:critic` → optional `dev:verifier` (`--mutate` or `verify-<app>`) → `verify-slice.sh` → (`/dev:handoff`).
- **Governance & self-evolution**: `/dev:improve-codebase-architecture` → `/dev:retro` → `/dev:correct` / `/dev:no-prose`.
- **Ambitious wishes** (wishful-empirical): 10x/100x perf Fitness Harness, `delete half`, isolated worktree hypotheses.

See [docs/practical-guide.md](./docs/practical-guide.md) for the full operator checklist and project overlays (`.agents/project-invariants.md`, `.agents/verify-project.sh`, `.agents/real-infra-paths`), and [docs/scenario-guidelines.md](./docs/scenario-guidelines.md) for natural-language-first Chinese user playbooks with Mermaid flowcharts (greenfield, bug fixes, refactoring, onboarding/handoff, perf/concurrency proof, E2E verification, and retros).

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
