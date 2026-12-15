# P0.1 / P0.2 — finite safety reference

A model is (S,I,T,P): finite integer state IDs, nonempty initial set I, explicit directed edges T, safe set P. All nondeterministic edges are possible. Environment assumptions must already be encoded in T; no inference about real systems is made. Safety means every reachable state belongs to P. Deadlock is not a safety violation unless explicitly outside P. No liveness, fairness, synthesis or Rust adapter is implemented.

VERIFIED requires a certificate R with I subset R subset P and closure under T. REJECTED requires a path from I to S minus P. UNKNOWN means exploration budget exhausted; it is not a certificate. The checker independently checks the explicit relation, not the correctness of the relation extracted from code. SHA-256 binds certificates to the serialized model, not to real-world semantics. The BFS producer and Floyd-Warshall test oracle are separate algorithms, but share the same input interpretation.

Run `python test_oracle.py` (Python 3, standard library). Exhaustively enumerate every directed graph (including self loops), nonempty initial subset and safe subset on 1–3 labeled states. Five analytical fixtures, four tampered certificate tests, one budget test. This is not a proof of correctness for arbitrary sizes. No Rust changes or GitHub push.
