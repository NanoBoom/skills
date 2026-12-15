# Executable Spec Template (<= 45-Line Boundary Memo + Narrow Interfaces + Failure Probes)

> Produced by `dev:architect` for Tier 2 slices or 2-round circuit-breaker redesigns. Once approved, `dev:builder` and `dev:adversary` execute in parallel against this contract.

## Part A — Boundary Memo (strictly <= 45 lines)

- **Slice ID / Goal**: `<slice-id>` — one sentence describing the observable capability or root-cause fix.
- **First principles & eliminated step**: what is the minimal core problem, and which layer/state/round-trip can be deleted outright?
- **In-Scope (`<= 6-8` production files)**: exact file paths.
- **Out-of-Scope**: paths this slice must not touch.
- **Examples**:
  - Satisfying: ...
  - Near miss (plausible on surface, actually wrong): ...

| INV ID | Explicit invariant / state transition | Compile/type/constructor guard | Fail-Open / Fail-Closed | Verification (Unit / VirtualClock / Fuzz-PBT / Real-Infra) |
|--------|---------------------------------------|--------------------------------|-------------------------|------------------------------------------------------------|
| INV-1  | ...                                   | ...                            | ...                     | ...                                                        |
| INV-2  | ...                                   | ...                            | ...                     | ...                                                        |

- **Performance & observability budgets**: external RTT cap / hot-path allocation target / 10x input memory growth terms / new metrics & label cardinality ceilings.
- **Complexity & subtraction budget**: max `N` new files, `M` exported types, `0` new config flags unless justified; duplicate paths to delete/unify: `<paths>`.
- **Pre-registered acceptance rubric (locked before coding)**:
  - [ ] `AC-1`: ...
  - [ ] `AC-2`: ...
  - [ ] Mechanical gate: `verify-slice.sh [--real-infra] [--mutate] <targets>` green (`>= 90%` coverage, reverse-dep tests, 0 anti-cheat/lint/arch violations).
  - [ ] Environment split: Offline Mock provable items vs mandatory Real-Infra items.

## Part B — Compilable / Type-Checkable Narrow Interfaces (Consumer-Defined DIP)

```text
// Replace with target language (Go / TypeScript / Python / Rust).
// Define only the minimal interface methods callers need, plus types that make illegal states unrepresentable.
interface NarrowDependency {
    doMinimal(ctx, req: ValidatedReq) -> (Result, Error)
}
```

## Part C — Critical Failure Probes / Invariant Test Skeletons

```text
// Probe 1 — Deterministic virtual-clock concurrency/timeout probe
// (Go 1.26 testing/synctest, JS/TS fake timers, Python freezegun/trio, Rust tokio::time::pause)
test_INV1_deterministic_concurrency():
    drive concurrent race / cancellation / retry timeout under virtual clock
    assert INV-1 holds with zero goroutine/task/resource leaks

// Probe 2 — Coverage-guided fuzz or property-based invariant test
// (go test -fuzz, fast-check, Hypothesis, proptest)
fuzz_INV2_invariant(arbitrary_or_legacy_input):
    execute state transition / decode-encode round-trip / conservation oracle
    assert INV-2 never breaks and never panics
```
