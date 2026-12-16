# Privacy Policy Requirements

| Field | Value |
|---|---|
| Document ID | SEC-08 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (publishes the notice) · DA-SEC (requirements) · DA-FE (privacy page) |
| Date | 2026-12-16 |
| Related | NFR-PRIV-01 – 06 · [DATA_RETENTION](../data/DATA_RETENTION.md) · [SECURITY §5, §10](../architecture/SECURITY.md) · [USER_MEMORY_LIFECYCLE](../data/USER_MEMORY_LIFECYCLE.md) · C-BUS-06, OQ-17 |

These are **requirements** for how the product handles personal data and what the public privacy notice must say. They are not legal advice; the DPDP Act, 2023 (India) and any other applicable law must be checked before public launch (OQ-17).

---

## 1. Data Inventory

| Category | Fields | Purpose | Legal basis (to confirm) | Retention | Shared with |
|---|---|---|---|---|---|
| Account | Google ID, email, name, avatar URL | Sign-in, account | Consent / contract | Until deletion | Google (sign-in) |
| Sessions | Session ID, expiry, user agent (hashed IP optional) | Security | Legitimate use | 7 days idle | — |
| Submitted code | Snippets, files | Analysis | Consent (user submits) | Transient 24 h (Redis); stored only if save-code is on | ML service (own); AI provider only after AI consent, masked |
| Code embeddings (R2) | Vectors of the user's units (`code_units`) | Similar-code search | Consent | With the scan | Embedding provider at creation time ([EMBEDDING_STRATEGY](../ai/EMBEDDING_STRATEGY.md)) |
| Results | Findings, risk, model outputs | History, dashboard | Contract | Until the user deletes the scan or account | — |
| Feedback & preferences | Verdicts, notes, policy | Personalization | Contract | Until deletion | Anonymized feedback in admin exports (no code, no IDs) |
| GitHub links | Installation ID, repo names | Repo scans | Consent (install) | Until uninstall/deletion | GitHub |
| Analytics events | Hashed user ID, event name, coarse properties | Product metrics | Legitimate use | 180 days | — |
| Audit logs | Internal IDs, action | Security | Legitimate use | 365 days | — |
| Backups | All of the above (minus transient code) | Recovery | Legitimate use | 28 days rolling | — |

The full schedule is in DATA_RETENTION §2; the privacy notice MUST match it.

## 2. Product Requirements

| ID | Requirement | Implemented by |
|---|---|---|
| PP-01 | Collect only `openid email profile` from Google (NFR-PRIV-01) | AUTHENTICATION_FLOW |
| PP-02 | Save-code defaults **off**; the toggle explains what changes | Settings page, FR-HIST |
| PP-03 | Before the first AI feature use, show a consent dialog naming the provider and stating that masked code excerpts are sent; record consent (audited); allow revoke (NFR-PRIV-06) | GUARDRAILS §3, AUDIT_LOGGING |
| PP-04 | Guest mode stores nothing beyond rate-limit counters (hashed IP, ≤ 24 h) | BUSINESS_LOGIC |
| PP-05 | Users can delete a scan, all stored code (#45), and their account; account deletion completes ≤ 24 h incl. caches (NFR-PRIV-02) | DATA_RETENTION §3–4 |
| PP-06 | Users can export their data (scan history JSON via exports; account data export R2) | Exports |
| PP-07 | Logs never contain code, tokens or full emails; user IDs hashed (NFR-PRIV-03) | LOGGING_MONITORING §3.4 |
| PP-08 | No cross-user data exposure (NFR-PRIV-04) | AUTHORIZATION_RULES |
| PP-09 | No advertising or third-party tracking scripts; analytics first-party only; no cookies except auth and theme | ADR-0020 |
| PP-10 | No use of user code to train models; feedback exports used for threshold tuning contain no code | ML_MODEL_SPECIFICATION, admin export |
| PP-11 | Children: service not directed at under-18s; terms state minimum age (to confirm per law) | Terms page |
| PP-12 | Breach notification: if personal data or code is exposed, notify affected users and, where required, the authority (SECURITY §9) | Incident process |
| PP-13 | Data location: name the hosting region(s) and providers | Privacy page |

## 3. Privacy Notice Content (`/privacy` page)

The page MUST contain, in plain language:

1. Who runs the service and a contact email.
2. What is collected (§1 table, simplified) and why.
3. How code is handled: never executed; transient copy for 24 h; stored only with opt-in; when it is sent to the AI provider (after consent, masked).
4. Retention periods for each category, including backups (28 days).
5. Third parties: Google (sign-in), hosting providers (Vercel, container host, MongoDB Atlas, Redis provider), GitHub (if connected), AI provider (if consented); region.
6. User rights and how to use them: access/export, correction (via Google profile), deletion (scan, stored code, account), withdrawing AI consent, disconnecting GitHub.
7. Cookies used (session, theme) and the absence of tracking cookies.
8. Security measures summary.
9. That this is a non-commercial portfolio project with no warranties (with Terms).
10. Last-updated date and change log; material changes announced in-app.

The Terms page (`/terms`) covers acceptable use (no uploading code you don't have the right to share), limits, no warranties and the minimum age.

## 4. Checks

| Check | When |
|---|---|
| Notice matches DATA_RETENTION and actual TTLs (script compares config TTLs with a table in the page source) | Each release |
| AI consent dialog and revoke path work (E2E-18) | Each release with AI on |
| Deletion completeness (SEC-20) | Each release |
| Owner legal check (OQ-17) | Before public beta (S10) |
