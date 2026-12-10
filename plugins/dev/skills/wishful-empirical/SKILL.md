---
name: wishful-empirical
description: >-
  Wishful Programming and Empirical Verification toolkit inspired by Lauren Tan
  (@poteto). Activate on natural-language requests for ambitious performance
  breakthroughs (10x/100x faster), radical simplification (delete half the code),
  turning bug history into property tests, proving invariants or finding
  counterexamples, empirical root-cause debugging, requirement sharpening
  (reframe/sharpen/in-your-own-words), or blind A/B/C ablation audits of
  AGENTS.md, skills, and rules.
---

# Wishful Programming & Empirical Verification

> **Core rule**: raise the goal high enough to force a better approach, and write the acceptance check so an independent observer can falsify your conclusion. Proving an unreachable upper bound or delivering the first counterexample with repeatable evidence is a first-class result.

## Minimal universal starter

```text
Within [scope], aim for [ambitious goal] while preserving [observable behavior & constraints].
First record [baseline], then run [cheapest experiment that distinguishes hypotheses] to pick the next step.
Deliver [repeatable evidence]. If the goal is unreachable, report the measured result, counterexample, or proven limit.
```

Always declare an **exploration budget** up front (max experiment rounds, max files touched, benchmark sample count) so open-ended goals never burn context unboundedly.

## Natural-language scenario routing

Load `references/playbook.md` (in this skill's directory) for the full template matching the user's request, and delegate heavy work to clean-context subagents (`dev:architect-planner`, `dev:ablation-critic`, `dev:invariant-hunter`, `dev:empirical-qa`) when available (otherwise run sequentially in clean steps):

| User intent | Primitive | Required falsifiable deliverable |
|-------------|-----------|----------------------------------|
| Ambiguous request or missing domain terms | `i lack the vocabulary` -> `Reframe` -> `Sharpen` -> `In-Your-Own-Words` | 8-12 distinguishing terms, executable brief, plus **1 satisfying example and 1 near-miss counterexample** |
| "Make this 10x / 100x faster" | `make this 100x faster` | Cold/hot baseline breakdown, irrelevant-cost elimination, highest-leverage prototype, same-workload speedup distribution, variance, equivalence check, rerun command, remaining physical limit |
| "Delete half the codebase without breaking anything" | `delete half` | Caller, legacy-data, and error-semantics inventory; duplicate responsibility; single independently revertible patch; old vs new fixture equivalence; net handwritten lines removed and unverified gaps |
| "Turn recurring bugs into property tests" | `turn every bug we've ever fixed into a property test` | Fix history -> domain property + valid input generator + independent oracle; run on pre-fix/mutated and current versions; smallest failing example + random seed |
| "Prove state machine / concurrency correctness" | `find all implicit invariants, formally prove them or find counterexamples` | Candidate invariants, explicit assumptions and model boundary; checkable proof, replayable counterexample, or explicit `UNRESOLVED` status with search bounds |
| "Unknown root cause / flaky failure" | `be empirical` | Competing hypotheses -> cheapest observation that separates them -> raw observations and how they dictate the next step |
| "Prove this change/design works" | `prove empirically` | Pre-registered fixed inputs and pass threshold before running -> baseline comparison, exact commands, raw measurements, run-to-run variance, and narrowest supported conclusion |
| "AGENTS.md / skills / rules are bloated" | Blind A/B/C rule ablation | Decompose claims -> mechanize checkable rules into types/lint/arch tests/PBT and delete prose -> freeze baseline -> 3 fresh sessions each for A (full) / B (domain only) / C (minimal) -> blind judge against pre-registered threshold -> reviewable deletion patch |

## Five high-leverage engineering wishes

Apply these during planning and deep refactoring (full briefs in `references/playbook.md`):

1. **Make illegal states unrepresentable**: enumerate states and transitions, prevent invalid combinations at compile/type construction time, and attack legacy deserialization entry points for counterexamples.
2. **Make crash recovery demonstrable**: kill the process at every persistence/side-effect boundary, prove restart yields the exact result of one clean run, and report the fault matrix plus first duplicate/omission trace.
3. **Decouple core business logic from infrastructure**: run all core rules offline, DB-free, with a fixed clock via narrow DIP interfaces, and diff outputs/rounding against the old entry point.
4. **Expose migration errors with historical data**: run migrations twice consecutively across every supported historical version, verifying idempotency, counts, and fields, or deliver the first lossy counterexample.
5. **Make capacity ceilings predictable**: scale input 10x and 100x under a fixed peak-memory budget, derive growth terms first, measure curves and integrity, and identify the exact input that first breaks the budget.

## Honest delivery checklist

Every result must explicitly state:
- **Denominator and bounds**: exact scope, sample count, and bounded search limits for any "all / half / Nx" claim.
- **Repeatable commands and seeds**: exact CLI commands and random seeds to reproduce.
- **Verified vs unverified**: separate Mock passes from Real-Infra passes and list untested corners honestly.
- **Mechanicalization first**: convert recurring failure modes into types, linters, architecture tests, or property tests rather than appending prose to `AGENTS.md`.
