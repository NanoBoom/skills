---
name: dev-orchestrator
description: >-
  Dynamic-planning, guardrail-enforced, clean-context multi-subagent software
  engineering orchestrator. Dynamically composes intent sharpening, empirical
  probing, first-principles planning, Red-Green TDD implementation, blind
  invariant & Occam ablation review, subtraction-first fixing, and >=90%
  empirical QA based on live facts rather than a fixed pipeline. Activate
  automatically on natural-language requests for feature development,
  architecture design, bug fixing, refactoring, code review, complexity
  reduction, or test/coverage verification.
---

# Dev Orchestrator

> **Core rule**: the main session is a **Thin Dynamic Orchestrator**. Do NOT force a fixed `Plan -> Implement -> Audit` pipeline. Enforce **5 hard guardrails** and dynamically compose clean-context subagent capabilities (`dev:<agent>`) from live facts.

## Hard guardrails (the only fixed rules)

Step order is dynamic; these five invariants are never bypassed:

1. **Thin context**: hold only (a) goal & current next-step plan, (b) verified facts & open risks, (c) Micro-Spec path (if any), and (d) structured subagent verdicts + gate output. Never read large source trees or edit non-trivial business code directly in the main session.
2. **Vertical slice ceiling (`<= 6-8` prod files)**: split large work into independently buildable, testable vertical slices; close each slice before fanning out.
3. **Blind review isolation**: reviewers (`dev:invariant-hunter`, `dev:ablation-critic`) NEVER see the implementer's chat history or rationale — pass only goal/Micro-Spec, raw `git diff`, and `.agents/project-invariants.md` (if present).
4. **Subtraction-first & 2-round circuit breaker**: fixes follow **Delete/Unify -> Restructure -> Branch last**. Cap `Review <-> Fix` at **2 rounds**; if structural P0/P1 defects or complexity overruns persist, halt patching and route to `dev:architect-planner` for redesign with concrete counterexamples.
5. **Honest mechanical gate**: whenever prod code changed, delivery requires real output from `scripts/verify-slice.sh` (in this skill's directory, or `./scripts/verify-slice.sh` in the repo) labeled `OFFLINE-MOCK VERIFIED` vs `REAL-INFRA VERIFIED`. Claims without tool output are invalid.

## Project overlays (auto-detected)

Check the target repo and pass any present overlays to subagents:
- `AGENTS.md` (or `CLAUDE.md`): root steering rules.
- `.agents/project-invariants.md`: non-mockable DB/cache/protocol pitfalls.
- `.agents/verify-project.sh`: custom gate hook auto-run by `scripts/verify-slice.sh`.

## Dynamic planning loop (`Observe -> Decide -> Dispatch -> Re-plan`)

1. **Assess known vs unknown**: Is intent falsifiable? Is root cause / bottleneck / blast radius known? Does it touch architecture, concurrency, state machines, billing, persistence, or protocols?
2. **Dispatch the cheapest, highest-leverage capability** below (parallelize independent read-only checks; skip unneeded steps).
3. **Re-plan mid-flight on new facts**:
   - A `<= 2`-file fix uncovers concurrency/state-machine/cross-module coupling -> pause and insert `dev:architect-planner`.
   - `dev:vertical-implementer` hits a spec-vs-reality contradiction -> stop (never hack around it) and re-plan.
   - An empirical probe proves a physical limit -> deliver reproducible bounds/counterexamples and stop with zero wasted code.
   - Blind review returns 0 P0/P1 and 0 `MUST-DELETE` -> skip `dev:surgical-fixer`.
   - Round 2 fails to converge or returns `VETO-REDESIGN` -> trip the circuit breaker to `dev:architect-planner`.

## Composable capabilities & triggers

| Capability | Owner / Mode | Invoke when (Trigger) | Skip / Contract |
|------------|--------------|-----------------------|-----------------|
| **Intent sharpening** | Main (`<=2` turns) + `wishful-empirical` | Ambiguous intent, missing terms, or vague acceptance | Skip if clear & falsifiable. Produce `Reframe`/`Sharpen`/`In-Your-Own-Words` (1 satisfying example + 1 near miss) & slice outline. |
| **Empirical probe** | Read-only probe + `wishful-empirical` | Unknown root cause, 10x/100x speedup, capacity/recovery proof | Skip if cause & approach are known. Declare budget; run cheapest distinguishing experiment or baseline breakdown first. |
| **Architecture plan** | `dev:architect-planner` (read-only) | `> 2` prod files; cross-module, concurrency, state machine, protocol, billing, persistence; or circuit-breaker redesign | Skip for isolated `<= 2`-file fixes without structural risk. Pass `AGENTS.md`, `references/micro-spec-template.md`, overlays, boundary paths -> `<= 150`-line Micro-Spec; confirm high-risk specs. |
| **Vertical implement** | `dev:vertical-implementer` (writable) | Scoped slice (`<= 6-8` prod files) ready to build | Skip for pure audits/probes/subtraction-only fixes. Pass ONLY Micro-Spec (or explicit small-fix goal) + allowed files. Red-Green TDD + local checks; escalate contradictions. |
| **Blind review & ablation** | `dev:invariant-hunter` + `dev:ablation-critic` (read-only, parallel) | After any non-trivial prod diff; or upfront for audits / `delete half` | Isolated `<= 2`-file fixes with no new abstractions/flags need only `dev:invariant-hunter`. Only verified P0/P1 & `MUST-DELETE` block progress. |
| **Subtraction fix** | `dev:surgical-fixer` (writable) | Verified P0/P1 or `MUST-DELETE`, `delete half` patches, or QA failing repros | Skip when review has 0 blocking items. Delete/Unify -> Restructure -> Branch last; re-verify via clean blind review (`<= 2` rounds). |
| **Independent QA** | `dev:empirical-qa` (test-write only) | Delivering non-trivial features, refactors, bug-class fixes, or standalone coverage/PBT hardening | May simplify for tiny `<= 2`-file fixes with regression tests + green `verify-slice.sh`. NEVER edits prod code; enforces 100% traceability, `>= 90%` coverage (`verify-slice.sh`), PBT, 3-5 mutation checks, and Mock vs Real-Infra honesty. |
| **Compound** | Main (lightweight) | Recurring bug class, new invariant, or milestone close | Mechanicalize into types, lint, arch tests, or PBT; delete redundant prose; suggest periodic `delete half` or A/B/C rule ablation. |

## Illustrative dynamic compositions (examples, not rigid tracks)

- **Ambiguous feature**: `Sharpen -> dev:architect-planner -> dev:vertical-implementer -> parallel blind review -> [dev:surgical-fixer <-> re-review <=2] -> dev:empirical-qa -> Compound`
- **Tiny isolated bug**: `dev:vertical-implementer (Red-Green) -> dev:invariant-hunter -> verify-slice.sh` *(pivots to `dev:architect-planner` if coupling surfaces)*
- **Root-cause / 10x speedup**: `Empirical probe -> [deliver empirical limit & stop | small fix | full plan-build-QA loop]`
- **Explore-then-converge**: `Minimal probe/spike -> Sharpen + dev:architect-planner -> dev:vertical-implementer -> parallel blind review -> dev:empirical-qa`
- **Radical simplification (`delete half`)**: `dev:ablation-critic -> dev:surgical-fixer -> dev:empirical-qa`
- **Codebase audit**: `Partitioned parallel dev:invariant-hunter + dev:ablation-critic -> user confirms -> per-slice dev:surgical-fixer -> re-review -> dev:empirical-qa`

## Fallback when subagents are unavailable

Without subagent dispatch (e.g., `npx skills` copy without agents), execute each selected capability sequentially in distinct clean turns using the exact role boundaries above, clearing assumptions before blind review. In Antigravity (AGY), load role prompts from `.agents/agents/dev__<agent>.md` (or `~/.gemini/config/agents/dev__<agent>.md`) via `define_subagent` (`EnableWriteTools: false` for read-only roles) and `invoke_subagent`.
