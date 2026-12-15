# E3 — Differential audit and implementation roadmap

Baseline: pentest30/Keel commit 0fa5cb81e6469a80f9324e996df1edb1d6c71f76. Static inspection only; Cargo unavailable. No repository changes. Python source inspection: E2.7–E2.9b README, E2.9f experiment.py, E2.10 README, E2.11 experiment.py, E2.12 README. E2.13 not executed.

## Preserve
- src/model.rs: durable/volatile transition semantics, named worst-case hypotheses.
- src/verify.rs: explicit BFS, property-specific verdicts, aggregate projection and screening.
- src/liveness.rs: fairness-aware SCC checking.
- src/synthesis.rs: typed candidate generation, pruning, reduction.
- src/ablation.rs: single/pair hypothesis withdrawal; src/evidence.rs: provenance; src/unknowns.rs: question tree.
- Existing repair, migration and Pareto interfaces. Migration currently verifies each intermediate on empty state (src/migrate.rs lines 23–27).

## P0 — Soundness and shared semantics
Define a versioned transition-model interface with state, initial states, successors, properties, fairness, bounds, provenance and unknowns. Adapt existing model without changing its semantics. Preserve legacy verdicts and witnesses. Add independent oracle fixtures for split writes, uncertain external effects, stale ownership, and stateful migration. Treat unsupported mechanisms as UNKNOWN, budget exhaustion as INCONCLUSIVE. No automatic promotion of a bounded result to universal proof.

## P1 — Counterexample replay
Replay concrete failure schedules on candidate protocols; reject only on an actual violation under the same semantics. Full verification for survivors. Compare exact accepted sets with existing synthesis at identical bounds. Measure total runtime including generation, replay and verification. E2.7 uses replay filtering, not general symbolic CEGIS.

## P2 — Semantic decomposition
Infer conservative dependency components from read/write footprints, transaction scope, channels, property scope and unknown effects. Preserve shared environment and fairness semantics. Fall back to product exploration if projection cannot be justified. Differential tests with explore_product enabled; include shared invariant, shared crash budget, aliases, unknown effects and intermediate-state safety. E2.9f only tests graph construction, not soundness of decomposition.

## P3 — Feasibility and law discovery
Extend ablation and unknowns, rather than replace them. Enumerate capability subsets and requirement relaxations, return inclusion-minimal sufficient sets, counterexamples and scope. Distinguish minimal from minimum-cost; exclude vacuous antecedents and tautologies. Never claim UNSAT beyond complete search bounds. E2.10 mines manually defined features; E2.11 enumerates hand-built configurations, not generic synthesis.

## P4 — Symbolic backend
Encode the same transition semantics, initially bounded safety only. Compare exact solution sets against BFS. Solver timeout or unsupported fairness must not become VERIFIED. E2.9b symbolic model is restricted to sequential delivery and one crash (two-crash hybrid); E2.12 SMT uses specialized local equations, not full Rust semantics. Measure memory and coupled workloads before selecting default backend.

## P5 — Stateful migration and domain expansion
Carry pending messages, durable data and in-flight work across version switches. Model external payment ambiguity, stock rights, compensation failures and fencing using explicit transitions. Add AEP adapter only after shared semantic contract stabilizes; evidence is not proof of extraction fidelity.

## Defer
Symmetry E2.8 (small measured reduction in restricted grammar), generic modularity and performance domains until semantics and validation are stable. Keep Python as independent experimental oracle, not production runtime.

## Acceptance gates
1. Existing Rust tests pass (not run here).
2. Exact verdict parity on common bounded models, with counterexample replay.
3. Metamorphic tests: rename, independent reordering, strengthened requirements, added failure behaviors, unknown effects, budget exhaustion.
4. No critical false VERIFIED on independent fixtures.
5. E2.13 independent benchmark, with pre-registered cases and scoring, before claims of superiority.

## Source links
- https://github.com/pentest30/Keel/blob/0fa5cb81e6469a80f9324e996df1edb1d6c71f76/src/verify.rs#L497-L613
- https://github.com/pentest30/Keel/blob/0fa5cb81e6469a80f9324e996df1edb1d6c71f76/src/ablation.rs#L111-L205
- https://github.com/pentest30/Keel/blob/0fa5cb81e6469a80f9324e996df1edb1d6c71f76/src/migrate.rs#L23-L27
