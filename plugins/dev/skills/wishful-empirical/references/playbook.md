# Wishful Programming & Empirical Verification Playbook

> Distilled and operationalized from Lauren Tan (`@poteto`) Wishful Programming & Empirical Verification. Language-agnostic and reusable across any repository.

## 1. Requirement sharpening when intent is ambiguous (Stage 0)

### 1.1 `i lack the vocabulary`
When a user describes a feel or vague pain point, collect or extract three concrete anchors before naming anything:
- One example they like
- One example they dislike
- The observable difference between the two

### 1.2 `Reframe`
When one sentence could map to multiple distinct underlying mechanisms (for example, lost edits could mean draft persistence, autosave cadence, concurrent overwrite, or focus loss):
- Inspect raw artifacts (traces, logs, recordings, handler code).
- Teach 8-12 precise terms ranked by impact (borrowing from adjacent domains and verifying usage).
- Rewrite the request using the terms that actually fit.

### 1.3 `Sharpen`
When the target is clear but the approach and acceptance check are vague, rewrite the draft into an executable brief specifying:
1. **Raw evidence**: which real trace, failing sample, protocol frame, or metric grounds the work.
2. **Specialist method**: how a domain specialist would measure, model, or decompose it.
3. **Independent check**: an external, falsifiable check that could disprove the claim.
- Route technical choices decidable by prototype into experiments; return product/experience trade-offs to the requester.

### 1.4 `In-Your-Own-Words`
Restate the problem and desired outcome in plain words, and always include:
- **One satisfying example**
- **One near miss** (sounds reasonable on the surface, but violates the real intent)

## 2. Six high-leverage wishful & empirical templates

Replace bracketed placeholders with real modules, workloads, metrics, or commit history:

### 2.1 `make this 100x faster`
> For `[operation]`, measure `[metric]` on `[workload]` (cold and hot paths, decomposing request/decode/compute/I/O/render). Identify components that would not change the conclusion even if reduced to zero. Find the dominant cost. Try the change with the largest plausible effect (questioning why work is repeated at all). Rerun the same workload, verify output equivalence, and report the measured speedup distribution, sample count, rerun command, and remaining physical limit.

### 2.2 `delete half the codebase without breaking anything`
> Within `[module]`, inventory callers and observable behavior, including old data formats, defaults, and error semantics. Find responsibilities implemented twice or dead compatibility branches. Produce one reviewable, independently revertible patch, and run both old and new implementations on the same fixtures/contract tests. Report net handwritten lines removed, branches kept and why, and any behavior still unverified.

### 2.3 `turn every bug we've ever fixed into a property test`
> Inspect `[fix history / git log / regression tests]`. Map each recurring bug class to a domain **Property** (idempotency, conservation, monotonicity, round-trip, state-machine invariant), a valid **Input Generator**, and an independent **Oracle**. Run the property against both pre-fix (or mutated) and current versions. Keep the smallest failing example and random seed. Explain any fix better covered by another test type.

### 2.4 `find all implicit invariants, formally prove them or find counterexamples`
> For `[state machine / protocol / module]`, derive candidate invariants from callers, persistence boundaries, and state transitions. State assumptions and the model boundary explicitly. For each invariant, supply a checkable proof, a replayable counterexample (one counterexample refutes a universal claim), or an explicit `UNRESOLVED` status with exact search bounds.

### 2.5 `be empirical`
> List competing explanations for `[symptom]`. Design and run the **cheapest observation** that cleanly distinguishes them. Show exact raw observations and how they eliminate hypotheses and determine the next step.

### 2.6 `prove empirically`
> Test the claim `"[claim]"` against `[baseline]`. **Pre-register** the fixed inputs, sample count, and pass criterion before running. Deliver exact commands, raw measurements, variation across runs, and the **narrowest conclusion** the data supports.

## 3. Five engineering wish templates

| Direction | Ready-to-use brief |
|-----------|--------------------|
| **1. Unrepresentable illegal states** | Enumerate all states and legal transitions in `[state machine/model]`. Refactor types and constructors so invalid combinations fail at compile/type-check time, supply rejected examples, and attempt to construct counterexamples via legacy JSON/DB deserialization entry points. |
| **2. Demonstrable crash recovery** | Simulate process exit at every persistence and external side-effect boundary of `[job/sync/settlement]`. Verify restart converges to the exact result of one clean execution. Output a fault-point matrix and keep the shortest trace that produces duplication or omission. |
| **3. Core logic decoupled from infra** | Run all business cases of `[pricing/routing/rules]` offline, DB-free, under a fixed clock. Extract minimal consumer-defined DIP interfaces and compare outputs/amounts/rounding item-for-item against the existing entry point. |
| **4. Historical-data migration safety** | Run `[migration]` twice consecutively across every supported historical version sample. Verify idempotency, record counts, and business fields, and deliver the first counterexample that loses or distorts data. |
| **5. Predictable capacity ceilings** | Scale `[batch/stream/cache]` input 10x and 100x while holding peak memory within a fixed budget. Derive input-proportional terms first, then measure memory curves, throughput, and output integrity, naming the exact input that first breaks the budget. |

## 4. Blind A/B/C ablation audit for AGENTS.md, skills, and rules

When prose instructions grow over time, audit them empirically instead of guessing:

1. **Inventory and mechanize first**:
   - Record path and byte count of every guide, skill, rule, and architecture note; break text into individual claims.
   - For each claim, link to the existing source of truth, implement a **mechanical check** (type, API, compiler rule, lint, architecture test, or property test), prove it fails on a violation, wire it into CI, and **delete the duplicated prose**.
   - Tag human-reader documentation (such as domain glossaries) explicitly so an agent-only benchmark never deletes human reference material by accident.
2. **Pre-register rubric and threshold**:
   - Pick 1-2 real tasks exercising the surviving guidance (including one that requires domain terminology).
   - Write an objective 10-point external-behavior rubric and stress cases before running, and register the keep rule (e.g., a larger instruction set must gain at least `+2` median points to stay).
3. **Freeze baseline and run 3x3 isolated sessions**:
   - **Arm A**: full instruction and skill set under evaluation.
   - **Arm B**: domain guidance only.
   - **Arm C**: minimal root guidance, no extra skills or docs.
   - Hold code baseline (including new mechanical checks), task, model, tools, and budget identical. Run 3 fresh isolated sessions per arm per task; inspect transcripts for contamination, injected text, opened files, and never-opened files.
4. **Blind judge and deletion patch**:
   - Strip branch names, commit IDs, arm labels, and run notes; send anonymized diffs and test/build artifacts to an independent judge plus automated probes.
   - Report per-run scores, group medians, probe results, never-opened files, and concrete help/hurt examples. To attribute a single file, vary that file alone. Propose resulting deletions as a reviewable patch and mechanize recurring failures.
