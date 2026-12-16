---
paths:
  - "apps/ml/**"
  - "ml-research/**"
  - "rules/**"
---
# ML service and research rules

- Read first: docs/ml/ML_ARCHITECTURE.md, the docs/ml spec for the model or stage you touch, docs/analysis/MODEL_OUTPUT_SCHEMA.md.
- User code is never executed, imported or compiled. Analyzer subprocesses follow docs/security/CODE_EXECUTION_SANDBOX.md (no shell, fixed args, limits).
- Training and serving share the same preprocessing and feature code; FEATURE_SPEC v1 order must not change without a version bump.
- Models load only from the verified bundle (hash manifest); never download at runtime.
- No metric value is written into docs or model cards until it is measured; report numbers with the command that produced them.
- Tests: pytest unit + api + golden outputs (docs/testing/ML_TESTING.md, MODEL_REGRESSION_TESTING.md). Golden updates need a reason in the commit message.
- Large training runs happen in the owner's GPU notebook (T-HUM-007), not locally.
