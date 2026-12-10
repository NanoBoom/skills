---
name: dev-orchestrator
description: >-
  Self-routing, clean-context multi-subagent software engineering workflow
  (Plan -> Implement -> Blind Review & Ablation -> Subtraction-First Fix ->
  Empirical QA >=90% -> Compound). Activate automatically on natural-language
  requests for feature development, architecture design, bug fixing,
  refactoring, code review, complexity reduction, or test/coverage verification.
---

# Dev Orchestrator

> **Core rule**: the main session is a **Thin Orchestrator**. Keep its context clean and delegate planning, coding, blind review, ablation, fixing, and QA to isolated subagents (`dev:<agent>`).

## Orchestrator iron laws

1. **Thin context**: hold only (a) user goal and slice list, (b) current Micro-Spec path, (c) structured subagent verdicts, and (d) mechanical gate output. Do not read large source trees or edit non-trivial business code directly in the main session.
2. **Sharpen ambiguity first**: when intent is fuzzy or multi-interpretable, run **Stage 0** (`Reframe` / `Sharpen` / `In-Your-Own-Words` with 1 satisfying example and 1 near-miss counterexample) before planning.
3. **Vertical slices (`<= 6-8` production files)**: split large work into independently buildable and testable vertical slices; finish the full loop per slice before starting the next.
4. **Blind review and anti-complexity ratchet**: reviewers NEVER see the implementer's chat history or rationale. Fixes follow **Delete/Unify -> Restructure -> Branch last**.
5. **2-round circuit breaker and honest gates**: cap `Review <-> Fix` at **2 rounds** per slice. If structural P0/P1 issues or budget overruns persist after round 2, halt patching and return to Stage 1 redesign. Claims without mechanical output from `scripts/verify-slice.sh` (in this skill's directory, or `./scripts/verify-slice.sh` in the repo) are invalid.

## Project overlays (auto-detected)

Before Stage 1, check the target repository for optional overlays and pass them to subagents:
- Root steering rules: `AGENTS.md` (or `CLAUDE.md`).
- Runtime pitfalls: `.agents/project-invariants.md` (non-mockable DB/cache/protocol semantics).
- Custom gate hook: `.agents/verify-project.sh` (automatically run by `scripts/verify-slice.sh`).

## Natural-language triage

Route every request automatically without requiring slash commands:

| Track | Natural-language intent | Subagent pipeline |
|-------|-------------------------|-------------------|
| **Fast** | Tiny isolated change (`<= 2` files, no architecture/concurrency/state-machine/money/protocol risk) | `dev:vertical-implementer` (failing test first) -> `dev:invariant-hunter` -> `verify-slice.sh` |
| **Standard** | New feature, cross-module change, state machine, concurrency, API/protocol, refactor | **S0** sharpen & slice -> per slice: **S1** `dev:architect-planner` -> **S2** `dev:vertical-implementer` -> **S3** parallel `dev:invariant-hunter` + `dev:ablation-critic` -> **S4** `dev:surgical-fixer` (<=2 rounds / circuit breaker) -> **S5** `dev:empirical-qa` -> **S6** compound |
| **Empirical** | 10x/100x speedup, root-cause debugging, capacity/recovery proof | Load `wishful-empirical` -> baseline + cheapest distinguishing experiment -> enter **Standard** if code changes are needed |
| **Ablation** | "Delete half the code", simplify bloated module, audit `AGENTS.md`/skills | Load `wishful-empirical` -> `dev:ablation-critic` inventory -> `dev:surgical-fixer` revertible subtraction patch -> `dev:empirical-qa` equivalence checks |
| **Audit** | Full codebase or multi-module review | Partition non-overlapping dirs -> parallel `dev:invariant-hunter` + `dev:ablation-critic` -> merge P0/P1/`MUST-DELETE` -> user confirms -> slice through **S4 -> S3 -> S5** |

## Stage protocol (Stage 0 - Stage 6)

- **Stage 0 (Sharpen & Slice, main session, <=2 turns)**: only if ambiguous or large. Run `Reframe`, `Sharpen`, or `In-Your-Own-Words` (1 satisfying example + 1 near miss) from `wishful-empirical`, then propose vertical slices (`<= 6-8` prod files each).
- **Stage 1 (Plan -> `dev:architect-planner`, read-only)**: pass slice goal, `AGENTS.md`, `references/micro-spec-template.md` (in this skill's directory), `.agents/project-invariants.md` (if present), and target boundary paths. Require a `<= 150`-line Micro-Spec with invariants, unrepresentable illegal states, DIP narrow interfaces, perf/obs budgets, complexity/subtraction budget, and pre-registered acceptance rubric. Confirm high-risk specs with the user before coding.
- **Stage 2 (Implement -> `dev:vertical-implementer`, writable)**: pass ONLY the Micro-Spec and allowed boundary files. Require Red-Green TDD, high cohesion/low coupling/high performance, zero unrequested abstractions, and local checks. If the spec contradicts reality, stop and escalate instead of patching around it.
- **Stage 3 (Blind Review & Ablation -> parallel `dev:invariant-hunter` + `dev:ablation-critic`, read-only)**: pass ONLY the Micro-Spec, raw `git diff`, and `.agents/project-invariants.md` (if present). Never pass implementer rationale. Merge verified P0/P1 defects and `MUST-DELETE` verdicts. If both are zero, skip Stage 4 and go straight to Stage 5.
- **Stage 4 (Subtraction-First Fix -> `dev:surgical-fixer`, writable)**: pass Micro-Spec and merged issue list. Enforce Delete/Unify -> Restructure -> Branch last. Re-run Stage 3 blind review on the updated diff. After 2 rounds, if structural P0/P1 or `VETO-REDESIGN` remains, trigger the circuit breaker and return to Stage 1 with the concrete counterexamples.
- **Stage 5 (Independent QA -> `dev:empirical-qa`, test-write only)**: pass Micro-Spec, changed scope, and relevant fix history. QA must NEVER edit production code; on failure, return minimal failing repro + seed to Stage 4. Require: 100% spec traceability matrix, `>= 90%` coverage via `scripts/verify-slice.sh` (in this skill's directory), property-based tests for core invariants/bug classes, 3-5 mutation spot-checks (anti-test-theater), and honest `OFFLINE-MOCK` vs `REAL-INFRA` reporting.
- **Stage 6 (Compound & Mechanicalize, main session)**: turn recurring bug classes into types, compiler/lint rules, architecture tests, or property tests, and delete redundant prose. Suggest periodic `delete half` or A/B/C rule ablation at milestone boundaries.

## Fallback when subagents are unavailable

If the current harness has no subagent dispatch (for example, `npx skills` copy without agents), execute each stage sequentially in distinct, clean turns using the exact role boundaries above, explicitly clearing assumptions between implementation and blind review. In Antigravity (AGY), load role prompts from `.agents/agents/dev__<agent>.md` (or `~/.gemini/config/agents/dev__<agent>.md`) via `define_subagent` (`EnableWriteTools: false` for read-only roles) and `invoke_subagent`.
