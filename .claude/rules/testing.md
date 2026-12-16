---
paths:
  - "**/*.test.ts"
  - "**/*.test.tsx"
  - "**/*.spec.ts"
  - "**/tests/**"
  - "e2e/**"
  - "infra/k6/**"
---
# Test rules

- Follow the plan for the level you write: docs/testing/UNIT_TEST_PLAN.md, INTEGRATION_TEST_PLAN.md, E2E_TEST_PLAN.md, API_TEST_PLAN.md, AUTH_TESTING.md, SECURITY_TEST_PLAN.md, PERFORMANCE_TEST_PLAN.md, ML_TESTING.md.
- Name tests with the requirement or rule ID they prove (e.g. "BR-1.12 personalize is deterministic").
- No fixed sleeps; inject clocks; seed data through helpers; synthetic data only, never real user code or secrets (fake secrets use obviously fake prefixes).
- A failing test is fixed or the code is fixed; never delete or skip a test to get green without an entry in the handoff note.
