# End-to-End Test Plan: Complete User Journeys

| Field | Value |
|---|---|
| Document ID | TST-03 |
| Version | 1.0 (Draft) |
| Owner | DA-QA |
| Date | 2026-12-16 |
| Tool | Playwright 1.66 (`e2e/`) against Docker Compose (CI) or staging |
| Related | [PRD §6](../requirements/PRD.md) (journeys J-1 – J-7) · [ACCEPTANCE_CRITERIA](../requirements/ACCEPTANCE_CRITERIA.md) · [UI_UX_SPECIFICATION §3](../frontend/UI_UX_SPECIFICATION.md) · [RESPONSIVE_DESIGN §10](../frontend/RESPONSIVE_DESIGN.md) |

---

## 1. Journeys

| ID | Journey | Steps (abridged) | Assertions | Release | Suite |
|---|---|---|---|---|---|
| E2E-01 | Guest first result (J-1) | Landing → Try example → Analyze → Models tab | Result ≤ 10 s in CI; 3 model cards; no scan persisted; guest banner | R1 | smoke |
| E2E-02 | Sign in + analyze + read finding (J-2) | Login (test IdP) → Analyze → open issue drawer → close | Session cookie flags; markers on correct lines; drawer focus returns | R1 | smoke |
| E2E-03 | Cached re-analysis | Analyze same code twice | Second response `cached`; faster | R1 | smoke |
| E2E-04 | Degraded mode | Stop ML container → Analyze | Banner; rule findings only | R1 | nightly |
| E2E-05 | Noise control (J-3) | Mark false positive → re-analyze same code → policy Precision → Make default | Finding hidden; undo works; default persisted | R1/R2 | smoke |
| E2E-06 | Dashboard linking (J-4) | Seeded scans → click category bar → click scan | Views filter together; URL restores state on reload | R1 | nightly |
| E2E-07 | History management | Filter, paginate, delete scan | Deleted scan gone from list and trend | R1 | nightly |
| E2E-08 | Settings | Change policy, min severity, theme, save-code | Next scan applies; theme persists | R1 | nightly |
| E2E-09 | Upload ZIP (R2) | Upload fixture ZIP → progress → completed | Progress events, skipped files listed, heatmap | R2 | nightly |
| E2E-10 | Malicious ZIP | Upload zip-slip fixture | `ZIP_UNSAFE` shown with reason | R2 | nightly |
| E2E-11 | Repo scan (J-5) | Connect GitHub (stub) → scan → cancel → rescan | Cancel ≤ 5 s; diff after rescan | R2 | nightly |
| E2E-12 | Exports | Export JSON, SARIF, PDF | Files downloaded; SARIF validates | R2 | nightly |
| E2E-13 | Admin (J-7) | Admin login → overview → retry DLQ job → disable user | Audit entries; disabled user blocked next request | R1/R2 | nightly |
| E2E-14 | Non-admin on `/admin` | User opens `/admin` | 403 page | R1 | smoke |
| E2E-15 | Session expiry | Expire session (clock) → action | "Session expired" dialog → sign in → same URL | R1 | nightly |
| E2E-16 | Account deletion | Delete account (type-to-confirm) | Signed out; data purged (API check) | R2 | nightly |
| E2E-17 | Keyboard-only triage | Analyze → `j/k`, `Enter`, `2`, `Esc` | All reachable; focus visible | R1 | nightly |
| E2E-18 | AI explanation (flag on) | Grant consent → explain | Streamed text, citations, AI label; consent required first | R2 | nightly |
| E2E-19 | Mobile layout | E2E-01 and E2E-02 at 360 px (touch) | Simple editor, full-screen drawer, no horizontal scroll | R1 | nightly |

---

## 2. Projects and Browsers

| Project | Browser / device | Runs |
|---|---|---|
| `chromium` | Desktop Chrome 1280×800 | PR smoke + nightly |
| `firefox`, `webkit` | Desktop | Nightly |
| `mobile-chromium` | 360×740 touch | Nightly |
| `mobile-webkit` | 390×844 touch | Nightly |
| `tablet` | 768×1024 | Nightly |

## 3. Rules

| Rule | Detail |
|---|---|
| E-R1 | Use role/label locators (`getByRole`), never CSS classes |
| E-R2 | No fixed sleeps; wait for UI states or network responses |
| E-R3 | Each test seeds its own data through API helpers and cleans up |
| E-R4 | Every journey runs axe on its main screens (0 serious/critical) |
| E-R5 | Traces and videos kept on failure only |
| E-R6 | Flaky ⇒ quarantine within 1 day ([TESTING_STRATEGY §10](../delivery/TESTING_STRATEGY.md)) |

## 4. Commands

| Task | Command |
|---|---|
| Start stack | `docker compose -f infra/docker-compose.test.yml up -d --wait` |
| Smoke | `pnpm e2e -- --grep @smoke --project=chromium` |
| Full | `pnpm e2e` |
| Against staging | `E2E_BASE_URL=https://staging.<domain> pnpm e2e -- --grep @smoke` |
| Debug one test | `pnpm e2e -- e2e/journeys/analyze.spec.ts --debug` |
