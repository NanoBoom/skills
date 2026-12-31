# dev

V4 full-lifecycle, risk-floored multi-subagent software engineering workflow packaged as a portable, project-agnostic plugin for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

Unites **16 self-contained skills** (integrating the 14 lifecycle skills distilled from `pstack` and `mattpocock/skills` alongside `dev-orchestrator` and `wishful-empirical`), **3 permission-orthogonal roles** (`dev:builder`, `dev:critic`, `dev:verifier`), **three-layer workspace snapshot integrity**, and **deterministic Gate G verification** (`scripts/verify-slice.sh`). Multi-agent L2 (tab) / L3 (worktree) runtime routing and peer messaging are decoupled into the companion **[rodeo-mesh](../rodeo-mesh/README.md)** plugin (with native `git worktree` fallback when `rodeo` is unavailable).

## Skills (16)

### Core Orchestration & Empirical Engine
- **[dev-orchestrator](./skills/dev-orchestrator/SKILL.md)**: V4 dynamic risk-floored orchestrator uniting lifecycle playbooks, post-evidence activation, backend-agnostic L1/L2/L3 execution routing, isolated blind review & ablation, 2-round structural circuit breaker, and bundled `scripts/verify-slice.sh` (Gate G).
- **[wishful-empirical](./skills/wishful-empirical/SKILL.md)**: orthogonal Executable Wishful Programming & Empirical Verification engine (Fitness Harnesses, isolated worktree hypotheses, virtual-clock/fuzz/mutation/statistical arsenal, and Harness Pruning).

### 01 · Clarification & Prompt Craft
- **[in-your-own-words](./skills/in-your-own-words/SKILL.md)**: restate goals, assumptions, and satisfying/near-miss examples in plain language before acting.
- **[reframe](./skills/reframe/SKILL.md)**: teach 8–12 ranked domain terms, draw neighboring-field analogies, and rewrite vague descriptions.
- **[sharpen](./skills/sharpen/SKILL.md)**: deepen a task (rawest material, specialist methods, independent falsifiable check) and rewrite the prompt.
- **[grilling](./skills/grilling/SKILL.md)**: run a round-based design-tree interview across the decision frontier while looking up repo facts directly.

### 02 · Specification & Task Breakdown
- **[to-spec](./skills/to-spec/SKILL.md)**: synthesize discussed decisions into a formal spec with locked public test seams (local `.agents/specs/` or issue tracker).
- **[to-tickets](./skills/to-tickets/SKILL.md)**: slice work into independently verifiable tracer-bullet tickets with blocking edges and test seams (or expand–contract batches for wide refactors).

### 03 · Implementation & Empirical Verification
- **[tdd](./skills/tdd/SKILL.md)**: vertical-slice seam TDD (Red → Green separated from post-green review/refactor, boundary-only mocks, anti-pattern guards, deep-module seam vocabulary).
- **[create-verification-skill](./skills/create-verification-skill/SKILL.md)**: generate and prove a project-local `verify-<app>` skill (`.agents/skills/` or `.claude/skills/`) with Launch, Doctor, Drive, Evidence, Cleanup, and feature map.

### 04 · Collaboration & De-jargoning
- **[handoff](./skills/handoff/SKILL.md)**: write a redacted, timestamped handoff note to OS temp dir with artifact pointers and suggested `/dev:<skill>` picks.
- **[bro](./skills/bro/SKILL.md)**: restate the last message in crisp, plain human language without jargon.

### 05 · Architecture & Self-Evolution
- **[improve-codebase-architecture](./skills/improve-codebase-architecture/SKILL.md)**: YAGNI-scoped module-deepening scan rendered as a visual HTML report, followed by `/dev:grilling` and optional design-it-twice interface drafts.
- **[retro](./skills/retro/SKILL.md)**: session retrospective across 7 friction categories, routing mechanical checks to `/dev:correct` and judgment calls to `dev:critic`.
- **[correct](./skills/correct/SKILL.md)**: group recurring mistakes into classes and fix each at the highest level (architecture → types/lint/CI → behavioral tests → docs last).
- **[no-prose](./skills/no-prose/SKILL.md)**: inventory agent-facing prose, replace enforceable claims with checks, and prune survivors via blinded ablation eval.

## Agents (3 permission-orthogonal roles)

| Agent | Permission | Role |
|-------|------------|------|
| `dev:builder` | `workspace-write` | Clean-context vertical-slice seam TDD (`/dev:tdd`) implementer and subtraction-first fixer with `ESCALATE` trigger |
| `dev:critic` | `read-only` (+ `--expect no-changes`) | Clean-context blind correctness & test-quality reviewer, Occam ablation auditor, `<= 45`-line boundary designer, or architecture/fact explorer |
| `dev:verifier` | `test-write` (+ `--expect test-only`) | On-demand complementary adversarial/property/virtual-clock verifier, real-app `verify-<app>` runner, and diff-scoped `--mutate` enforcer |

Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`.

## Recommended Lifecycle Combos

- **Fast local fix / bug**: (`/dev:in-your-own-words`) → `/dev:tdd` via `dev:builder` → `verify-slice.sh` → (`/dev:correct` if recurring).
- **Complex feature / high-risk change**: (`/dev:reframe` → `/dev:sharpen` → `/dev:grilling`) → `/dev:to-spec` → `/dev:to-tickets` → (L1 subagent, L2 tab, or L3 parallel worktrees via `/rodeo-mesh:rodeo-mesh`) → per-slice `dev:builder` (`/dev:tdd`) → blind `dev:critic` → optional `dev:verifier` (`--mutate` or `verify-<app>` from `/dev:create-verification-skill`) → `verify-slice.sh` → (`/dev:handoff`).
- **Governance & self-evolution**: `/dev:improve-codebase-architecture` → `/dev:retro` → `/dev:correct` / `/dev:no-prose`.
- **Ambitious wishes**: `/dev:wishful-empirical` (10x/100x perf Fitness Harness, `delete half`, virtual-clock/fuzz promotion, worktree hypotheses).

## Optional Project Overlays

Any target repository may add optional overlays without modifying this plugin:

- `.agents/project-invariants.md`: non-mockable runtime pitfalls and rule-to-enforcement table.
- `.agents/verify-project.sh`: executable project verification hook (native checks, architecture tests, real-infra tests) invoked by `verify-slice.sh` (required for `--real-infra`).
- `.agents/real-infra-paths`: newline-separated regexes/path prefixes (`#` comments ignored) requiring `--real-infra`.
- `GLOSSARY.md`, `CODING_STANDARDS.md`, `docs/adr/`: read automatically when present.

For human operator playbooks, see [docs/practical-guide.md](../../docs/practical-guide.md) and [docs/scenario-guidelines.md](../../docs/scenario-guidelines.md) (8 Chinese scenario guidelines with Mermaid flowcharts).
