# dev

V2 guardrail-enforced, clean-context multi-subagent software engineering workflow packaged as a portable, project-agnostic plugin for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

Built around **objective risk-tiering (Tier 0 / Tier 1 / Tier 2)**, **3 orthogonal clean-context roles** (`dev:architect`, `dev:builder`, `dev:adversary`), **strong mechanical gates**, and an **executable wishful-empirical engine**:

- **Objective Risk-Tier Fast/Slow Lanes**: Tier 0 fast TDD fixes (`<= 2` prod files, no public signature/high-risk changes), Tier 1 standard review, and Tier 2 parallel `dev:builder` + `dev:adversary` against an `Executable Spec` (with optional dual pure-subtraction hostility and multi-slice worktree parallelism).
- **Executable Specs (`dev:architect`)**: `<= 45`-line boundary memo + compilable/type-checkable consumer-defined narrow interfaces + failure probe skeletons, invoked only for Tier 2 slices and 2-round circuit-breaker redesigns.
- **Unified Build + Subtraction-First Fix (`dev:builder`)**: Red-Green TDD for new slices and `Delete/Unify -> Restructure -> Branch last` for fixes, with built-in **`WISH_ESCALATION`** (stops band-aid patching on recurring symptoms or duplicate implementations) and **`RECOMMEND_CIRCUIT_BREAKER`**.
- **Executable Adversarial Verification & Itemized Occam Ablation (`dev:adversary`)**: never edits production code; runs real probes (virtual-clock concurrency, fuzz/property tests, `verify-slice.sh --test-only --mutate`) and MUST issue two independent blocking verdicts — **Executable Counterexamples/QA** and **Itemized Occam Ablation** (`MUST-DELETE` / `VETO-REDESIGN`).
- **Universal V2 Mechanical Gate (`scripts/verify-slice.sh`)**: anti-reward-hacking diff scan (unapproved test skips & unjustified lint suppressions across Go/JS-TS/Python/Rust), `--test-only`, Go automatic reverse-dependent `-race` regression, path-driven `BLOCKED_NEEDS_REAL_INFRA` (with `--allow-offline-mock` WIP escape hatch), `--strict`, and `--mutate` diff-level mutation testing.
- **Executable Wishful-Empirical Engine**: `Wish -> Fitness Harness (equivalence + multi-run statistical gate) -> dual-hypothesis worktree prototypes -> auto git checkout rollback`, modern empirical arsenal (`testing/synctest`, `go test -fuzz`, `fast-check`, `Hypothesis`, `proptest`, `gremlins`/`stryker`/`mutmut`/`cargo-mutants`, `benchstat`/`hyperfine`), Ratchet-to-Harness mechanization, and micro-benchmark Harness Pruning.

## Skills

- **[dev-orchestrator](./skills/dev-orchestrator/SKILL.md)**: V2 guardrail-enforced multi-subagent orchestrator with Tier 0/1/2 risk-tiering, Wish Escalation, 3 orthogonal roles, and the universal `scripts/verify-slice.sh` mechanical gate.
- **[wishful-empirical](./skills/wishful-empirical/SKILL.md)**: orthogonal Executable Wishful Programming & Empirical Verification engine (Fitness Harnesses, modern virtual-clock/fuzz/mutation/statistical arsenal, Ratchet-to-Harness, and Harness Pruning).

## Agents

| Agent | Mode | Role |
|-------|------|------|
| `dev:architect` | read-only | Tier 2 / circuit-breaker architect producing Executable Specs (`<= 45`-line memo + narrow interfaces + failure probes) |
| `dev:builder` | writable | Vertical slice Red-Green TDD implementer and subtraction-first fixer with `WISH_ESCALATION` & circuit-breaker triggers |
| `dev:adversary` | test-write | Blind executable adversary, itemized Occam ablation auditor, and empirical QA enforcing `verify-slice.sh --test-only` |

Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`.

## Optional project overlays

Any target repository may add up to three optional, project-specific overlays without modifying this plugin:

- `.agents/project-invariants.md`: non-mockable runtime pitfalls (DB pool protocols, cache/cluster quirks, wire-format traps). Never duplicate rules already enforced by compilers or linters.
- `.agents/verify-project.sh`: executable custom project gate hook (architecture tests, benchmarks) automatically invoked by `verify-slice.sh`.
- `.agents/real-infra-paths`: newline-separated regexes/path prefixes (lines starting with `#` ignored) that require `--real-infra` in `verify-slice.sh` (overrides the built-in default infra path patterns).
