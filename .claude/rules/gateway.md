---
paths:
  - "apps/gateway/**"
  - "packages/contracts/**"
---
# Gateway (Express) rules

- Read first: docs/backend/BACKEND_ARCHITECTURE.md, docs/backend/API_SPECIFICATION.md, docs/backend/BUSINESS_LOGIC.md for the rule IDs you implement.
- Contract first: change `packages/contracts/gateway.yaml` (or `ml.yaml`) and regenerate types before handlers.
- Every query on user data filters by `userId`; foreign resources return 404 (docs/backend/AUTHORIZATION_RULES.md).
- Every request body/query is a Zod schema with unknown keys rejected (docs/backend/REQUEST_VALIDATION.md); errors use the envelope and codes in docs/architecture/ERROR_HANDLING.md.
- Every Redis key comes from the key builders and has a TTL (docs/architecture/REDIS_DESIGN.md). Limits come from docs/security/RATE_LIMITING.md.
- Security-relevant writes are audited in the same transaction (docs/security/AUDIT_LOGGING.md).
- Never log code, tokens or emails; add a marker test when a new path handles code.
- Tests: unit (Vitest), integration with Testcontainers, generated authz-matrix cases (docs/testing/INTEGRATION_TEST_PLAN.md, API_TEST_PLAN.md, AUTH_TESTING.md).
