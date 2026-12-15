---
name: dev-orchestrator
description: >-
  V2 guardrail-enforced multi-subagent software engineering orchestrator with
  objective risk-tiering (Tier 0/1/2), 3 orthogonal clean-context roles
  (dev:architect, dev:builder, dev:adversary), executable adversarial
  verification, Wish Escalation, and mechanical slice gates. Activate
  automatically for feature development, architecture design, bug fixing,
  refactoring, code review, complexity reduction, or verification.
---

# Dev Orchestrator V2 — Objective Risk-Tiering & 3-Role Adversarial Loop

> The main session is a **Thin Orchestrator** owning risk tiering, clean-context dispatch, and mechanical gates. Ambitious goal exploration, fitness harnesses, and empirical convergence belong to the orthogonal `wishful-empirical` skill.

## 1. Objective Risk-Tier Fast/Slow Lanes

High-risk areas (extend via `.agents/project-invariants.md` / `.agents/real-infra-paths`): concurrency/distributed state/CRDT, auth/security, billing/ledger, DB/cache/migrations, hot-path transport/protocols, bootstrap/deploy/infra.

| Tier | Objective trigger | Execution lane | Model/effort routing |
|------|-------------------|----------------|----------------------|
| **Tier 0** (Fast) | `<= 2` prod files, no public/exported signature change, no high-risk area | `dev:builder` (Red-Green TDD) -> `verify-slice.sh` (optional `dev:adversary`) | Fast coding model |
| **Tier 1** (Standard) | `3-6` prod files **or** public signature change, no high-risk area | `dev:builder` -> `dev:adversary` (blind `--test-only`) -> `[dev:builder <-> dev:adversary <= 2 rounds]` | Balanced `dev:builder`; high-reasoning `dev:adversary` |
| **Tier 2** (High-Risk) | `> 6` prod files (must split into `<= 6-8` file vertical slices), high-risk area, or 2-round circuit breaker | `dev:architect` (Executable Spec) -> **parallel** `dev:builder` (impl) + `dev:adversary` (spec-driven adversarial/property tests) -> `dev:adversary` blind audit (`--test-only`; `--mutate` on critical diffs) -> `[dev:builder <-> dev:adversary <= 2 rounds]` | Highest reasoning for `dev:architect` & `dev:adversary`; strong coding model for `dev:builder` |

- **Dual-hostility subtraction audit**: on high-risk or `delete half` campaigns, dispatch a **second parallel `dev:adversary`** focused purely on Occam subtraction hostility — zero added wall-clock latency, maximum deletion rigor.
- **Multi-slice worktree parallelism**: disjoint vertical slices run in parallel linked `git worktree`s (e.g., via `herdr` or `git worktree add`), merging only after each slice passes `verify-slice.sh`.
- **Wish Escalation Trigger (anti-Tier-0 patch inertia)**: if any lane discovers it is patching a recurring symptom, maintaining duplicate implementations, or adding a flag/special-case to mask structure, STOP patching immediately and escalate to Tier 2 + `wishful-empirical` (`delete half` / redesign).

## 2. Five Non-Negotiable Hard Guardrails

1. **Thin context**: hold only (a) goal & risk tier, (b) verified facts & open risks, (c) Executable Spec path (if any), and (d) subagent verdicts + `verify-slice.sh` output. Never read large source trees or edit non-trivial prod code in the main session.
2. **Vertical slice ceiling (`<= 6-8` prod files)**: split larger work into independently buildable, testable vertical slices and close them in dependency order.
3. **Strict blind isolation**: `dev:adversary` NEVER sees `dev:builder`'s chat history or excuses — pass only Executable Spec, raw `git diff`, and `.agents/project-invariants.md` (if present). Both blocking outputs (Executable Counterexamples/QA + Itemized Occam Ablation) are mandatory to `PASS`.
4. **Subtraction-first & 2-round circuit breaker**: `dev:builder` fixes follow **Delete/Unify -> Restructure -> Branch last**. Cap `dev:adversary <-> dev:builder` at **2 rounds**; on non-convergence, `VETO-REDESIGN`, or `RECOMMEND_CIRCUIT_BREAKER`, halt patching and route to `dev:architect` for redesign.
5. **Honest mechanical gate**: production changes require real output from `scripts/verify-slice.sh` (in this skill's directory, or `./scripts/verify-slice.sh` in the repo): anti-reward-hacking scan, reverse-dep tests, `>= 90%` coverage, linter/arch checks, and path-driven `--real-infra` (`--allow-offline-mock` is strictly `OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)`).

## 3. Project Overlays (Auto-Detected)

Pass any present target-repo overlays to subagents:
- `AGENTS.md` / `CLAUDE.md`: root steering rules.
- `.agents/project-invariants.md`: non-mockable runtime/DB/cache/protocol pitfalls.
- `.agents/verify-project.sh`: custom project gate auto-run by `scripts/verify-slice.sh`.
- `.agents/real-infra-paths`: optional path regexes/prefixes requiring `--real-infra`.

## 4. Roles & Cross-Harness Dispatch

| Role | Permission | Responsibility |
|------|------------|----------------|
| `dev:architect` | `read-only` | Tier 2 / circuit-breaker redesign; outputs Executable Spec (`references/micro-spec-template.md`) |
| `dev:builder` | `workspace-write` | Red-Green TDD + subtraction-first fixes; `WISH_ESCALATION` / `RECOMMEND_CIRCUIT_BREAKER` triggers |
| `dev:adversary` | `test-write` (no prod edits) | Executable counterexamples (virtual-clock/fuzz) + itemized Occam ablation + empirical QA (`--test-only`) |

Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`. In Antigravity (AGY), load `.agents/agents/dev__<agent>.md` (or `~/.gemini/config/agents/dev__<agent>.md`) via `define_subagent` (`EnableWriteTools: false` for `dev:architect`; `true` for `dev:builder` and `dev:adversary`) and `invoke_subagent`. Without subagent dispatch, execute each role in clean sequential turns clearing assumptions before blind audit.
