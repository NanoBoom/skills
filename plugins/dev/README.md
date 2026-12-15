# dev

V3 dynamic, risk-floored multi-subagent software engineering workflow packaged as a portable, project-agnostic plugin for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

Empirically validated against V2 and minimal baselines across stratified single-shot and 7-step continuous-evolution benchmarks, built around **5 minimal constraints**, **3 permission-orthogonal roles** (`dev:builder`, `dev:critic`, `dev:verifier`), **deterministic Gate G verification**, and an **orthogonal Wishful-Empirical engine**:

- **Dynamic Planning + Risk-Triggered Verification Floors**: default fast floor (`Build -> verify-slice.sh`) for isolated bug fixes and mechanical renames; risk-triggered floor (`Build -> Blind Review -> verify-slice.sh`) for high-risk domains, behavioral contract changes, or unverified cross-module coupling — with asymmetric escalation (escalate freely; never unilaterally downgrade triggered blind review).
- **Instance-Isolated Orthogonal Roles**: `dev:builder` (`workspace-write`), `dev:critic` (`read-only` + `--snapshot-check --expect no-changes`), and `dev:verifier` (`test-write` + `--snapshot-check --expect test-only`). Upfront design, blind correctness review, and focused Occam ablation run as separate clean-context `dev:critic` instances (a designing critic never reviews the resulting diff).
- **Post-Evidence Activation & Bounded Remediation**: never pre-schedule extra agents before diff evidence justifies them; fixes follow `Delete/Unify -> Restructure -> Branch last` with a **2-round structural circuit breaker**.
- **Deterministic Mechanical Gate (`scripts/verify-slice.sh`, Gate G)**: non-mutating workspace integrity snapshots (`--snapshot-save` / `--snapshot-check`), diff telemetry, secret & anti-reward-hacking scans across Go/JS-TS/Python/Rust, honest `--real-infra` requiring `.agents/verify-project.sh`, project-default coverage (no forced global 90%), Go reverse-dependent `-race` regression, and diff-scoped `--mutate`.
- **Orthogonal Wishful-Empirical Engine**: `Wish -> Fitness Harness -> isolated worktree hypotheses -> safe discard`, modern empirical arsenal (virtual-clock concurrency, fuzz/PBT, diff mutation, statistical benchmarks), Ratchet-to-Harness, and stratified + continuous-evolution Harness Pruning.

## Skills

- **[dev-orchestrator](./skills/dev-orchestrator/SKILL.md)**: V3 dynamic risk-floored orchestrator with 3 permission-orthogonal roles, three-layer permission integrity, 2-round structural circuit breaker, and bundled `scripts/verify-slice.sh` (Gate G).
- **[wishful-empirical](./skills/wishful-empirical/SKILL.md)**: orthogonal Executable Wishful Programming & Empirical Verification engine (Fitness Harnesses, modern empirical arsenal, Ratchet-to-Harness, and benchmark-driven Harness Pruning).

## Agents

| Agent | Permission | Role |
|-------|------------|------|
| `dev:builder` | `workspace-write` | Clean-context Red-Green TDD implementer and subtraction-first fixer with `ESCALATE` trigger |
| `dev:critic` | `read-only` (+ `--expect no-changes`) | Clean-context blind correctness reviewer, focused Occam ablation auditor, or on-demand `<= 45`-line boundary designer |
| `dev:verifier` | `test-write` (+ `--expect test-only`) | On-demand independent adversarial/property/virtual-clock test writer and diff-scoped `--mutate` verifier |

Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`.

## Quick Usage Examples

### Everyday delivery (`dev-orchestrator`)

- **Fast local fix / mechanical rename**: *"Fix the off-by-one boundary in `src/window.py` (or rename `foo` -> `bar` across modules), add a failing regression test first, and pass `verify-slice.sh`."*
- **High-risk change**: *"Harden the credit reservation ledger against concurrent oversell and expired-commit races. Run TDD via `builder`, save a snapshot and run a blind read-only `critic` review, then invoke `verifier` for multi-thread / virtual-clock probes."*

### Wishful programming (`wishful-empirical`)

Raise the bar high enough to force architectural breakthroughs and require falsifiable proof:

- **10x / 100x faster**: *"Make `[hot path]` 10x–100x faster with strict output equivalence. Lock exploration caps, build a single-command Fitness Harness (equivalence + `benchstat -count=6` / `hyperfine`), test competing hypotheses in isolated `git worktree`s, discard losing worktrees, and deliver reproducible stats or the proven physical limit."*
- **Delete half**: *"Cut handwritten production code in `[module]` roughly in half without changing any v1/v2 observable behavior or error semantics. Inventory callers/legacy formats, unify duplicates, verify equivalence on shared fixtures, and run an independent subtraction `critic`."*
- **Bug-class promotion**: *"Mine recent fixes in `[module]`, turn recurring concurrency/boundary bugs into deterministic virtual-clock (`testing/synctest`, fake timers, `freezegun`, `tokio::time::pause`) or fuzz/property tests, and run `verify-slice.sh --mutate`."*
- **Sharpen vague intent**: *"I lack the vocabulary: I like `[A]` and dislike `[B]`. Reframe with 8–12 domain terms, sharpen into a falsifiable brief, and provide 1 satisfying example + 1 near-miss counterexample before coding."*
- **High-leverage wishes & empirical debugging**: *"Don't patch yet — list >=2 competing hypotheses and run the cheapest distinguishing experiment"* / *"Make illegal states unrepresentable and attack legacy deserialization for counterexamples"* / *"Run migrations twice consecutively across all historical versions and verify idempotency."*

## Optional project overlays

Any target repository may add up to three optional, project-specific overlays without modifying this plugin:

- `.agents/project-invariants.md`: non-mockable runtime pitfalls (DB pool protocols, cache/cluster quirks, wire-format traps). Never duplicate rules already enforced by compilers or linters.
- `.agents/verify-project.sh`: executable project verification hook (native checks, architecture tests, real-infra tests) automatically invoked by `verify-slice.sh` (required for `--real-infra`).
- `.agents/real-infra-paths`: newline-separated regexes/path prefixes (`#` comments ignored) requiring `--real-infra` via `.agents/verify-project.sh`.
