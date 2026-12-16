---
paths:
  - "apps/web/**"
  - "packages/ui-tokens/**"
---
# Web (Next.js) rules

- Read first: docs/frontend/FRONTEND_ARCHITECTURE.md, the frontend doc for the area you touch, docs/architecture/DESIGN_SYSTEM.md.
- Web never reads domain collections and never calls the ML service. Domain data only through the BFF route (`app/api/bff/**`) to the Gateway, using the typed client generated from `packages/contracts`.
- Render user code and AI text as text only (Monaco model, escaped JSX); never `dangerouslySetInnerHTML` (docs/security/UNTRUSTED_CODE_HANDLING.md).
- Every screen has loading, empty and error states and passes axe (no serious/critical).
- Use role/label queries in tests; Playwright journeys live in `e2e/` (docs/testing/E2E_TEST_PLAN.md).
- Client env vars are only `NEXT_PUBLIC_*`; secrets stay server-side.
