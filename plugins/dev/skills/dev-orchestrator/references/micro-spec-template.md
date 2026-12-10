# Micro-Spec Template (Universal, <= 150 lines)

> **Slice ID**: `<slice-id>` · **Goal**: One sentence describing the observable capability or root-cause fix.

## 1. First principles and scope
- **Minimal core problem**: stripped of legacy framing, what actually must be solved?
- **Eliminable work**: which layer, translation, or I/O round-trip can be removed outright?
- **In-Scope (`<= 6-8` production files)**: exact file paths.
- **Out-of-Scope**: paths this slice must not touch.
- **Satisfying example vs near-miss counterexample**:
  - Satisfying: ...
  - Near miss (sounds plausible, actually wrong): ...

## 2. Explicit invariants and state machine
> Apply `find all implicit invariants` and `make illegal states unrepresentable`:

| ID | Invariant / Transition | How illegal states are prevented (type / constructor / atomic op) | Failure boundary (Fail-Open / Fail-Closed) | Check (Unit / PBT / Real-Infra) |
|----|------------------------|-------------------------------------------------------------------|--------------------------------------------|---------------------------------|
| INV-1 | ... | ... | ... | ... |
| INV-2 | ... | ... | ... | ... |

## 3. High cohesion, low coupling, and DIP boundaries
- **Consumer-defined narrow interfaces**: minimal signatures needed by callers.
- **Dependency direction**: confirm strict adherence to repository DAG / layering rules.
- **Core decoupled from infrastructure**: how core rules run offline, DB-free, with a fixed clock.

## 4. Performance and observability budgets
- **Performance**: latency / external RTT / allocation target / memory growth at 10x-100x input.
- **Observability**: metrics (with explicit label cardinality upper bound), trace spans/events, log redaction.

## 5. Complexity budget and subtraction plan (Anti-Ratchet)
- **Addition cap**: max `N` new files, `M` exported types/interfaces, `K` config flags (default 0).
- **Subtraction plan**: duplicate paths, dead flags, or redundant wrappers to delete or unify in this slice.

## 6. Pre-registered acceptance rubric
> Locked before coding; never lowered after implementation:
1. **Requirements**:
   - [ ] AC-1: ...
   - [ ] AC-2: ...
2. **Mechanical gate**: `scripts/verify-slice.sh` passes (`>= 90%` coverage on changed modules, 0 lint/arch/race failures).
3. **Property tests**: invariants (idempotency, conservation, monotonicity, round-trip, state transitions) to verify with randomized inputs and seed reporting.
4. **Empirical claim (if any)**:
   - Claim, fixed inputs, baseline command, pass threshold.
   - Explicitly separate Offline Mock proof vs Real-Infra proof.
