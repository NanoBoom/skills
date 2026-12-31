---
name: dev-orchestrator
description: >-
  V4 full-lifecycle, risk-floored multi-subagent orchestrator uniting 14
  lifecycle skills (clarify, spec/tickets, seam TDD, real-app verification,
  handoff/bro, architecture/retro/correct/no-prose), 3 orthogonal roles
  (dev:builder, dev:critic, dev:verifier), blind review, and Gate G.
  Activate for features, fixes, refactors, reviews, governance, or verification.
---

# Dev Orchestrator V4 — Full-Lifecycle Dynamic Workflow

> Maximum engineering judgment on *how* to solve; minimal, non-negotiable verification floors on *high-risk* decisions. Fitness harnesses and empirical playbooks live in `/dev:wishful-empirical`.

## 1. Five Core Constraints

1. **Dynamic Planning (`Observe -> Assess Risk -> Select -> Execute -> Evaluate -> Re-plan`)**: choose the cheapest sufficient step from live facts; never pre-schedule extra agents before evidence justifies them.
2. **Risk-Triggered Verification Floors (asymmetric escalation)**:
   - **Default floor**: `Build -> verify-slice.sh` (isolated fixes, mechanical renames, local helpers).
   - **Risk-triggered floor**: `Build -> Blind Review (dev:critic) -> verify-slice.sh` (concurrency/state machines, auth/security, billing/ledger, persistence/migrations, protocols, infra, behavioral contract changes, or unverified cross-module coupling). `> 6–8` prod files triggers risk re-evaluation, not automatic ceremony.
   - **Asymmetry**: escalate freely; never downgrade a triggered blind review unless the diff is mechanically proven trivial (docs/comments/pure rename) or user-approved.
3. **Independent Context & Permission Integrity**:
   - `dev:critic` never sees `dev:builder`'s rationale — pass only goal/spec/memo, raw `git diff`, and `.agents/project-invariants.md` / `CODING_STANDARDS.md` (if present).
   - **Instance isolation**: a `dev:critic` that authored a boundary memo must never review its diff (spawn a fresh instance).
   - **Snapshots**: run `verify-slice.sh --snapshot-save <file>` before dispatching `dev:critic` or `dev:verifier`; check afterward with `--snapshot-check <file> --expect no-changes` (`dev:critic`) or `--expect test-only` (`dev:verifier`).
4. **Bounded Remediation (2-Round Structural Circuit Breaker)**:
   - Fix order: **Delete/Unify -> Restructure -> Branch last**.
   - Cap **structural** review-fix cycles at **2 rounds** (lint/typos excluded). On non-convergence, `VETO-REDESIGN`, or `ESCALATE`, stop patching and pivot to a fresh `dev:critic` redesign or user decision.
5. **Evidence-Based Delivery**:
   - Run `scripts/verify-slice.sh` (in this skill's directory). Respect repo native checks and coverage config. Claims without raw output are invalid; state Mock vs. Real-Infra honestly (`--real-infra` requires `.agents/verify-project.sh`).

## 2. Lifecycle Playbooks & Skill Routing

- **Fast fix / bug**: (`/dev:in-your-own-words`) -> `/dev:tdd` via `dev:builder` (existing public seam) -> `verify-slice.sh` -> (`/dev:correct` if recurring).
- **Complex / high-risk feature**: (`/dev:reframe` / `/dev:sharpen` / `/dev:grilling`) -> lock seams in `/dev:to-spec` -> `/dev:to-tickets` (or fresh `dev:critic` `<= 45`-line memo) -> (L1/L2/L3 dispatch via `/rodeo-mesh:rodeo-mesh` when needed) -> per-slice `dev:builder` (`/dev:tdd`) -> blind `dev:critic` -> on-demand `dev:verifier` (`--mutate`, or `verify-<app>` from `/dev:create-verification-skill`) -> `verify-slice.sh` -> (`/dev:handoff`).
- **Governance**: `/dev:improve-codebase-architecture` -> `/dev:retro` -> `/dev:correct` / `/dev:no-prose`.
- **Utilities & wishes**: `/dev:bro` (plain language), `/dev:handoff` (cross-session), `/dev:wishful-empirical` (10x/100x perf, delete half, worktree hypotheses).

## 3. On-Demand Capabilities (Post-Evidence)

| Capability | Trigger | Owner |
|------------|---------|-------|
| Boundary Memo (`<= 45` lines) | Multi-subsystem design or circuit-breaker redesign | Fresh `dev:critic` |
| Blind Review (Correctness & Tests) | Risk floor, TDD seam risk, or unexpected coupling | Fresh `dev:critic` (`--expect no-changes`) |
| Focused Ablation Review | Post-diff: new abstractions/flags, bloat, or `delete half` | Parallel `dev:critic` |
| Adversarial Verifier | Post-review: race/property/perf gap or real-app proof | `dev:verifier` (`--expect test-only`) |
| Multi-Agent Runtime (L2/L3) | Heterogeneous CLI, persistent peer collab, parallel writers, or competing hypotheses | `/rodeo-mesh:rodeo-mesh` (fallback: `git worktree`) |

## 4. Roles & Dynamic Execution Routing (L1 -> L2 -> L3)

| Role | Permission | Responsibility |
|------|------------|----------------|
| `dev:builder` | `workspace-write` | Seam TDD (`/dev:tdd`), subtraction-first fixes; `ESCALATE` on missing seam/patch inertia |
| `dev:critic` | `read-only` (`--expect no-changes`) | Blind review (TDD/standards), ablation, `<= 45`-line memo, read-only exploration |
| `dev:verifier` | `test-write` (`--expect test-only`) | Adversarial/virtual-clock/fuzz probes, `verify-<app>`, `--mutate` |

Decouple **role** from **execution tier** (pick cheapest sufficient):
- **L1 (Subagent, default)**: single-writer slice or same-harness blind review (`dev:<agent>` -> `dev__<agent>` outside Claude Code; AGY: `define_subagent` on `dev__<agent>.md`, `EnableWriteTools: false` for `dev:critic`; else sequential turns).
- **L2 (`rodeo` Tab via `/rodeo-mesh:rodeo-mesh --tier L2`)**: heterogeneous CLI (`agy`/`codex`/`claude`/`pi`), steerable specialist, or long verify without concurrent writers (new Tab, never split; `--barrier blind --write read-only` for `dev:critic`).
- **L3 (`rodeo` Worktree via `/rodeo-mesh:rodeo-mesh --tier L3`)**: parallel disjoint writers, competing hypotheses, or isolated branches with bounded peer Mailbox (`--acl`). Merge at one point + Gate G + blind `dev:critic` (fallback: `git worktree`).

Pass overlays (`AGENTS.md`/`CLAUDE.md`, `.agents/project-invariants.md`, `CODING_STANDARDS.md`, `.agents/verify-project.sh`, `.agents/real-infra-paths`) when present.
