---
name: wishful-empirical
description: >-
  Executable Wishful Programming & Empirical Verification engine. Owns
  ambitious goal exploration (10x/100x faster, delete half), fitness harnesses
  (equivalence + multi-run statistical gates), modern empirical arsenals
  (virtual-clock concurrency, fuzzing/PBT, diff mutation, benchstat/hyperfine),
  Ratchet-to-Harness mechanization, and micro-benchmark harness pruning.
  Orthogonal to dev-orchestrator.
---

# Wishful-Empirical V2 — Executable Wish Engine & Empirical Arsenal

> **Orthogonal boundary**: `dev-orchestrator` owns delivery tiering, role isolation, and slice gates; this skill owns **ambitious goal exploration, falsifiable fitness harnesses, and empirical convergence**.
> **Core rule**: raise the goal high enough to force a better approach, and encode acceptance as an executable check an independent observer can falsify. Proving a physical limit or delivering the first counterexample is a first-class result.

## 1. Executable Wish Loop

```text
Wish (ambitious goal + explicit exploration budget)
  -> Fitness Harness (single-command equivalence check + multi-run statistical gate, e.g. benchstat -count=6 / hyperfine)
  -> Budgeted hill-climbing or dual-hypothesis competing prototypes (parallel git worktrees)
  -> Auto `git checkout` rollback if equivalence fails or improvement is not statistically significant
  -> Deliver repeatable empirical proof, or proven physical bound / first counterexample
```

Always lock **three exploration budget caps** up front: max experiment rounds, max files touched, and benchmark sample count (default `>= 6`).

## 2. Natural-Language Scenario Routing (full recipes in `references/playbook.md`)

| User intent | Protocol | Falsifiable deliverable |
|-------------|----------|-------------------------|
| Ambiguous request / missing terms | `i lack the vocabulary` -> `Reframe` -> `Sharpen` -> `In-Your-Own-Words` | 8-12 distinguishing terms, executable brief, **1 satisfying + 1 near-miss example** |
| "Make this 10x / 100x faster" | Fitness hill-climbing / dual-hypothesis worktrees: cold/hot breakdown -> drop zero-impact costs -> highest-leverage redesign | Same-workload statistical delta (`benchstat`/`hyperfine`), equivalence proof, physical limit |
| "Delete half without breaking anything" | `delete half` subtraction: caller/legacy-data/error inventory -> single revertible deletion patch -> fixture equivalence | Net handwritten lines removed, kept branches with rationale, unverified corners |
| "Recurring bugs keep coming back" | Bug-class promotion: fix history -> domain property + generator + independent oracle -> fuzz / virtual-clock test | Pre-fix failing / post-fix passing minimal repro + seed |
| "Prove state machine / concurrency right" | Invariant proof & counterexample hunt: enumerate implicit invariants & model boundary -> proof / counterexample / bounded `UNRESOLVED` | Runnable probe (`synctest` / fake clock / fuzz) or explicit search bounds |
| "Unknown root cause / prove it works" | `be empirical` / `prove empirically`: pre-register inputs & thresholds -> cheapest distinguishing experiment | Exact commands, raw measurements, variance, narrowest supported conclusion |

## 3. Modern Stack Empirical Arsenal (replaces legacy random-only unit tests)

1. **Deterministic virtual-clock concurrency**: Go 1.26 `testing/synctest`, JS/TS fake timers (Vitest/Jest), Python `freezegun`/`trio`, Rust `tokio::time::pause` — zero-flake timeout, retry, cancellation, and leak counterexamples without `sleep`.
2. **Coverage-guided fuzzing & property tests**: `go test -fuzz`, `fast-check`, `Hypothesis`, `proptest` / `cargo-fuzz` — turn protocol decoders, state machines, and conservation invariants into persistent counterexample engines.
3. **Diff-level mutation testing**: `verify-slice.sh --mutate` (`gremlins unleash --diff`, `stryker`, `mutmut`, `cargo-mutants`) — kill surviving mutants and eliminate test theater.
4. **Statistical benchmarking**: `go test -bench -benchmem -count=6` + `benchstat`, `hyperfine`, `pytest-benchmark`, `criterion` — require statistical significance (`p < 0.05`) and allocation deltas, never single-run noise.

## 4. Ratchet-to-Harness & Lightweight Harness Pruning

- **Ratchet-to-Harness**: every P0/P1 escape or cross-module regression MUST be mechanized into compile-time types, architecture tests, `verify-slice.sh` / `.agents/verify-project.sh`, or fuzz/virtual-clock tests — **never** just appended as another prose sentence in `AGENTS.md`.
- **Harness Pruning**: periodically run the fixed micro-benchmark A/B/C script protocol in `references/playbook.md` (Arm A full / Arm B core / Arm C minimal under identical mechanical gates) and submit deletion patches for zero-lift instructions.

## 5. Honest Delivery Checklist

- **Denominator & bounds**: exact scope, sample count, and search limits for every "all / half / Nx" claim.
- **One-command reproduction**: copy-pasteable commands and random seeds.
- **Mock vs Real-Infra**: state explicitly what was verified offline vs against real infrastructure, and list untested corners.
