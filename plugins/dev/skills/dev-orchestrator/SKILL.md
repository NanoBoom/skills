---
name: dev-orchestrator
description: >-
  V3 dynamic, risk-floored multi-subagent software engineering orchestrator
  with 3 permission-orthogonal roles (dev:builder, dev:critic, dev:verifier),
  clean-context blind review, bounded structural remediation, and deterministic
  mechanical verification (Gate G). Activate for feature work, bug fixing,
  refactoring, review, complexity reduction, or verification.
---

# Dev Orchestrator V3 — Dynamic Planning with Risk-Triggered Verification Floors

> Give the model maximum engineering judgment on *how* to solve; enforce minimal, non-negotiable verification floors on *high-risk* decisions. Deep exploration, fitness harnesses, and empirical playbooks live in `wishful-empirical` (load only on demand).

## 1. Five Core Constraints

1. **Dynamic Planning (`Observe -> Assess Risk -> Select Capability -> Execute -> Evaluate -> Re-plan`)**: choose the cheapest sufficient next step from live facts. Never pre-schedule extra agents before diff evidence justifies them.
2. **Risk-Triggered Verification Floors (asymmetric escalation)**:
   - **Default floor**: `Build -> verify-slice.sh` (mechanical verification). Use for isolated bug fixes, mechanical symbol renames (even across many files), and local internal helpers.
   - **Risk-triggered floor**: `Build -> Independent Blind Review (dev:critic) -> verify-slice.sh`. Triggered when the change touches high-risk domains (concurrency/state machines, auth/security, billing/ledger, persistence/migrations, protocols, infra), changes behavioral public/serialized contracts, or introduces cross-module coupling without mechanical equivalence proof. Large diff scope (`> 6–8` prod files) triggers risk re-evaluation, not automatic ceremony.
   - **Asymmetry**: escalate anytime new facts warrant it; never unilaterally downgrade a triggered blind review unless the final diff is mechanically proven trivial (docs/comments/pure rename) or the user approves.
3. **Independent Context & Three-Layer Permission Integrity**:
   - `dev:critic` NEVER sees `dev:builder`'s chat history or rationale — pass only goal/memo, raw `git diff`, and `.agents/project-invariants.md` (if present).
   - **Instance isolation**: a `dev:critic` instance that authored an upfront design MUST NOT be reused as the blind reviewer of the resulting implementation (spawn a fresh `dev:critic` instance).
   - **Three-layer enforcement**: combine native sandbox/tool restrictions with workspace snapshots — run `verify-slice.sh --snapshot-save <file>` before dispatching `dev:critic` or `dev:verifier`, and verify afterward with `--snapshot-check <file> --expect no-changes` (`dev:critic`) or `--expect test-only` (`dev:verifier`).
4. **Bounded Remediation (Subtraction-First & 2-Round Structural Circuit Breaker)**:
   - Fixes follow **Delete/Unify -> Restructure -> Branch last**.
   - Cap **structural** review-fix cycles at **2 rounds** (trivial lint/typo fixes do not consume structural rounds). On non-convergence, `VETO-REDESIGN`, or `ESCALATE`, stop patching and pivot to a fresh `dev:critic` redesign or user decision.
5. **Evidence-Based Delivery**:
   - Run `scripts/verify-slice.sh` (in this skill's directory, or `./scripts/verify-slice.sh` in the repo). Respect target-repo native checks and coverage config (never impose artificial coverage floors). Claims without raw tool output are invalid; report Mock vs Real-Infra boundaries honestly (`--real-infra` requires `.agents/verify-project.sh`).

## 2. On-Demand Capability Activation (Post-Evidence)

| Capability | Activate ONLY when evidence justifies it | Owner |
|------------|------------------------------------------|-------|
| Requirement Sharpening | Ambiguity affects observable behavior | Main + `wishful-empirical` |
| Boundary Design Memo (`<= 45` lines) | Non-obvious multi-subsystem design or circuit-breaker redesign | Fresh `dev:critic` (read-only) |
| Blind Correctness Review | Risk floor triggered or unexpected coupling found | Fresh `dev:critic` (`--expect no-changes`) |
| Focused Ablation Review | **Post-diff**: diff adds new abstractions/flags/layers, bloats LOC, or task is `delete half` | Parallel `dev:critic` (subtraction focus) |
| Executable Adversarial Verifier | **Post-review**: critic flags untestable race/property/perf gap, or user requests fuzz/bench proof | `dev:verifier` (`--expect test-only`) |
| Worktree Parallelism | Independent competing hypotheses or disjoint slices | Linked `git worktree` |

## 3. Roles, Overlays & Cross-Harness Dispatch

| Role | Permission | Responsibility |
|------|------------|----------------|
| `dev:builder` | `workspace-write` | TDD implementation, refactoring, subtraction-first fixes; escalates recurring patch inertia (`ESCALATE`) |
| `dev:critic` | `read-only` (+ `--expect no-changes`) | Clean-context blind review, focused Occam ablation, or `<= 45`-line boundary design (one job per instance) |
| `dev:verifier` | `test-write` (+ `--expect test-only`) | On-demand independent adversarial/property/virtual-clock tests and diff-scoped `--mutate` verification |

Pass target-repo overlays (`AGENTS.md`/`CLAUDE.md`, `.agents/project-invariants.md`, `.agents/verify-project.sh`, `.agents/real-infra-paths`) when present. Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`. In Antigravity (AGY), load `.agents/agents/dev__<agent>.md` (or `~/.gemini/config/agents/dev__<agent>.md`) via `define_subagent` (`EnableWriteTools: false` for `dev:critic`; `true` for `dev:builder` and `dev:verifier`). Without subagent dispatch, execute each role in clean sequential turns.
