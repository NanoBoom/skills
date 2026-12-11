# dev

Dynamic-planning, guardrail-enforced, clean-context multi-subagent software engineering workflow packaged as a portable plugin for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

Designed to break the cycle of *"every review finds more severe bugs, and every fix adds systemic complexity"* without forcing a rigid `Plan -> Implement -> Audit` pipeline, by combining **5 non-negotiable guardrails** with dynamically composed subagent capabilities:

- **Thin Dynamic Orchestrator + Clean-Context Subagents**: the main session observes live facts, dynamically picks or re-plans the next capability (skipping unnecessary steps or pivoting mid-flight), and delegates heavy work to isolated subagents.
- **First-Principles Micro-Specs**: lock explicit invariants, unrepresentable illegal states, DIP narrow interfaces, perf/observability budgets, and a complexity/subtraction budget before writing code.
- **Dual Blind Review & Occam Ablation**: `dev:invariant-hunter` hunts replayable counterexamples; `dev:ablation-critic` runs ablation checks on every added abstraction, flag, or branch and issues `MUST-DELETE` or `VETO-REDESIGN`.
- **Subtraction-First Fix + 2-Round Circuit Breaker**: Delete/Unify first, Restructure second, Branch last; halt and redesign if structural P0/P1 defects persist after 2 rounds.
- **Independent Empirical QA (`>= 90%`)**: spec traceability matrix, property-based testing, mutation spot-checks against test theater, and honest separation of `OFFLINE-MOCK` vs `REAL-INFRA`.
- **Wishful Programming & Empirical Verification**: requirement sharpening (`Reframe`, `Sharpen`, `In-Your-Own-Words`), high-leverage empirical templates (`100x faster`, `delete half`, `turn every bug into a property test`, `find all implicit invariants`, `be empirical`, `prove empirically`), and blind A/B/C rule ablation.

## Skills

- **[dev-orchestrator](./skills/dev-orchestrator/SKILL.md)**: dynamic-planning, guardrail-enforced multi-subagent orchestrator that composes sharpening, empirical probing, first-principles planning, Red-Green TDD, blind invariant & ablation review, subtraction-first fixing, and `>= 90%` empirical QA on demand, bundled with a universal `scripts/verify-slice.sh` mechanical gate.
- **[wishful-empirical](./skills/wishful-empirical/SKILL.md)**: Wishful Programming and Empirical Verification toolkit (`@poteto` methodology) for ambitious optimization, radical simplification, property testing, invariant hunting, empirical root-cause debugging, requirement sharpening, and A/B/C rule ablation.

## Agents

| Agent | Mode | Role |
|-------|------|------|
| `dev:architect-planner` | read-only | First-principles vertical-slice planner producing `<= 150`-line Micro-Specs with invariants and complexity/subtraction budgets |
| `dev:vertical-implementer` | writable | Clean-context Red-Green TDD implementer bound strictly to the Micro-Spec |
| `dev:invariant-hunter` | read-only | Blind adversarial reviewer hunting broken invariants, replayable counterexamples, and non-mockable runtime defects |
| `dev:ablation-critic` | read-only | Blind Occam's Razor and ablation reviewer auditing net complexity delta and vetoing patch-on-patch ratchets |
| `dev:surgical-fixer` | writable | Subtraction-first fixer (`Delete/Unify -> Restructure -> Branch last`) with circuit-breaker escalation |
| `dev:empirical-qa` | test-write | Independent QA enforcing spec alignment, `>= 90%` coverage, property tests, mutation spot-checks, and empirical benchmarks |

Outside Claude Code, adapters rewrite `dev:<agent>` to `dev__<agent>`.

## Optional project overlays

Any target repository may add two optional, project-specific files without modifying this plugin:

- `.agents/project-invariants.md`: non-mockable runtime pitfalls (database/pool protocols, cache script quirks, wire-format traps). Never duplicate rules already enforced by compilers or linters.
- `.agents/verify-project.sh`: executable custom project gate hook (architecture tests, benchmarks) automatically invoked by `verify-slice.sh`.
