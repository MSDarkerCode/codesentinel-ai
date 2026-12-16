# Business Logic: CodeSentinel AI Gateway

| Field | Value |
|---|---|
| Document ID | BE-03 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · Manav Sharma (rule owner) |
| Date | 2026-12-16 |
| Related | [FUNCTIONAL_REQUIREMENTS](../requirements/FUNCTIONAL_REQUIREMENTS.md) · [SYSTEM_DESIGN §4–§8](../architecture/SYSTEM_DESIGN.md) · [DATABASE_SCHEMA](../architecture/DATABASE_SCHEMA.md) · [API_SPECIFICATION](API_SPECIFICATION.md) · [ACCEPTANCE_CRITERIA](../requirements/ACCEPTANCE_CRITERIA.md) |

Each rule has an ID (`BR-x.y`), the requirement it implements, the module that owns it and the test that proves it. **Rules live in `modules/*` only**; routes and workers call modules. Values marked † are configuration (OQ-08).

---

## 1. Analysis Pipeline (snippet)

Owner: `modules/analysis` · FR-ANL-01–05, 11, 12 · ADR-0014

The orchestrator MUST run these steps in this order:

| Step | Rule | ID |
|---|---|---|
| 1 Validate size | Reject > 2,000 lines or > 200 KB † with `PAYLOAD_TOO_LARGE` (`details.limitLines`, `actualLines`) before any other work | BR-1.1 |
| 2 Normalize | `normalizeCode`: CRLF→LF, strip trailing whitespace, collapse ≥ 3 blank lines, strip BOM, end with one `\n` ([SYSTEM_DESIGN §4.4](../architecture/SYSTEM_DESIGN.md)) | BR-1.2 |
| 3 Model set | Read active model set (`cs:ml:modelset`, 60 s); on miss call ML `/v1/models` | BR-1.3 |
| 4 Cache lookup | Key `cs:cache:an:{sha256(normalized)}:{lang}:{modelSet}`; policy and preferences are **not** in the key | BR-1.4 |
| 5 ML call | On miss: ML `/v1/analyze` (15 s). Store result (gzip, 7 d †) unless cache-write shedding is on | BR-1.5 |
| 6 Degrade | ML unreachable or breaker open ⇒ in-process `fallbackRules`, `degraded: true`, **not cached**. ML **timeout** ⇒ `ML_TIMEOUT` (no fallback) | BR-1.6 |
| 7 Personalize | Pure `personalize(base, { policy, minSeverity, suppressed })` (§1.1) | BR-1.7 |
| 8 Persist | Signed-in only (§2). Guests: nothing written; response `persisted: false` | BR-1.8 |
| 9 Memory | Push scan summary to `cs:mem:{uid}:recent` (keep 10); delete `cs:dash:{uid}:*` | BR-1.9 |
| 10 Quota | Count one scan against the daily quota only after a successful response (§8) | BR-1.10 |
| 11 Respond | `{ scan }` with `cached`, `degraded`, timings | BR-1.11 |

`language: "auto"` is resolved by ML; `LANGUAGE_AMBIGUOUS` and `UNSUPPORTED_LANGUAGE` from ML pass through unchanged.

### 1.1 Personalization (pure function)

```
input: ML result (units with calibrated probs + thresholds; findings), policy, minSeverity, suppressed fingerprints
1. For each unit: label = ensemble.prob ≥ thresholds[policy]; agreement from per-model labels
2. Model findings: keep only units labelled 1 under the policy (ML_MODEL_SPECIFICATION §6.1);
   Python/JS units: model findings only at the Precision threshold (OQ-29, proposed)
3. Drop findings with severity < minSeverity (they still count in risk)
4. Mark findings whose fingerprint ∈ suppressed as suppressed=true (excluded from risk and counts, kept for "Show suppressed")
5. Recompute unit/file/scan risk with ADR-0016 using non-suppressed findings, excluding `kind: quality` (CODE_QUALITY_METRICS §4)
6. Counts by severity and category
```

| ID | Rule |
|---|---|
| BR-1.12 | Same inputs ⇒ same output (property test). No I/O inside `personalize` |
| BR-1.13 | Changing policy MUST NOT call ML again (US-021): reevaluate re-runs `personalize` on stored probabilities |
| BR-1.14 | Per-scan `options.policy` overrides the preference for that scan only (FR-PREF-02) |

---

## 2. Scan Lifecycle and Persistence

Owner: `modules/scans`, `modules/jobs` · FR-HIST-01, FR-ANL-08

```mermaid
stateDiagram-v2
    [*] --> completed: snippet (sync)
    [*] --> queued: upload / repo / PR
    queued --> running: worker picks up
    queued --> cancelled: user cancels
    running --> completed
    running --> failed: retries exhausted / unrecoverable
    running --> cancelled: cancel flag seen between batches
    completed --> [*]
    failed --> queued: admin retry
```

| ID | Rule |
|---|---|
| BR-2.1 | Snippet scans: insert issues first, then the scan with `status: completed` (crash leaves orphans that the sweeper removes; lists show only `completed`) |
| BR-2.2 | Async scans: create scan `queued` with `job.jobId` before enqueueing; summary fields and `completed` are set in **one** final update |
| BR-2.3 | Only these transitions are allowed (diagram); any other update throws `CONFLICT` |
| BR-2.4 | A scan stuck in `running` with no job activity for 30 min † is marked `failed` with `JOB_TIMEOUT` by the sweeper (every 5 min) |
| BR-2.5 | `codeStored = preferences.saveCode` at scan time. If true, write `scan_sources` (snippets fully; uploads/repos only files with issues, ≤ 1 MB). Always write transient code `cs:code:{scanId}` for 24 h (ADR-0014) |
| BR-2.6 | Every scan stores `modelSet`, model versions, rule-pack version and `policy` (FR-ML-10) |
| BR-2.7 | Title defaults: snippet → first unit name + extension (`copy.c`); upload → archive or first file name; repo → `owner/repo@ref`; PR → `owner/repo #n` |
| BR-2.8 | `riskScore` and counts exclude suppressed and false-positive findings |

---

## 3. History, Trends, Dashboard

Owner: `modules/history` · FR-HIST-02–04, FR-DASH-01–04

| ID | Rule |
|---|---|
| BR-3.1 | History lists only `completed` scans, newest first; cursor = opaque `(createdAt, _id)`; `limit` 1–100, default 20 |
| BR-3.2 | Filters: `from`/`to`, `language`, `source`, `minRisk`, `q` (text index on title). Unknown filters are rejected by validation |
| BR-3.3 | Trends for `7d`/`30d`/`90d`: daily buckets in UTC with `avgRisk` and `scans`; 90 d returns weekly buckets (≤ 13 points) |
| BR-3.4 | KPIs over the range: `scans` = completed scans; `avgRisk` = mean `riskScore`; `openIssues` = non-suppressed issues with status `open`/`confirmed` in the latest scan of each title; `fixRate` = issues marked `fixed` via diff ÷ all non-suppressed issues in range |
| BR-3.5 | KPI deltas compare with the previous period of equal length |
| BR-3.6 | Dashboard summary cached 5 min per `(uid, range)` and invalidated on new scan, scan delete or feedback |
| BR-3.7 | Recent scans (`/me.recent`) come from `cs:mem:{uid}:recent`; on miss rebuild from Mongo (FR-HIST-04) |

---

## 4. Re-scan and Diff

Owner: `modules/diff` · FR-HIST-05

| ID | Rule |
|---|---|
| BR-4.1 | `POST /scans/{id}/rescan` creates a new scan with `parentScanId = id`; same title and source |
| BR-4.2 | Classification by fingerprint (ADR-0015): **Fixed** = in parent, not in child; **New** = in child, not in parent; **Persisting** = in both. Suppressed findings are excluded from all three |
| BR-4.3 | Issues classified Fixed are marked `status: fixed` on the **parent** issue (feeds `fixRate`) |
| BR-4.4 | If `modelSet` differs between parent and child, the response sets `modelSetChanged: true` (UI warns that model changes may explain differences) |
| BR-4.5 | Each list capped at 200 items with `truncated` flags |

---

## 5. Feedback and Suppression

Owner: `modules/feedback`, `modules/memory` · FR-MEM-01, FR-MEM-02

| Verdict | Issue status | Suppression |
|---|---|---|
| `confirmed` | `confirmed` | Remove if present |
| `false_positive` | `false_positive` | **Add** `(userId, fingerprint)` |
| `wont_fix` | `wont_fix` | Remove if present (still visible, excluded from `openIssues`) |
| cleared (DELETE) | `open` | Remove if present |

| ID | Rule |
|---|---|
| BR-5.1 | One current verdict per `(userId, issueId)` (unique index); changing it overwrites; note ≤ 500 chars |
| BR-5.2 | Issue update + feedback upsert + suppression change run in **one MongoDB transaction**; then update Redis `cs:mem:{uid}:supp` (rebuildable) |
| BR-5.3 | Suppression is **per user and per fingerprint**: it hides that finding in all of the user's future scans, never other users' |
| BR-5.4 | Suppressed findings are returned only with `includeSuppressed=true` and are excluded from risk, counts, exports (unless `includeSuppressed=true`) and weaknesses |
| BR-5.5 | Feedback on an issue whose scan was deleted is impossible (404); deleting a scan deletes its feedback but **keeps** suppressions (the user's decision about that code pattern stays) |
| BR-5.6 | Feedback triggers `aggregate-weaknesses` for the user (debounced 60 s via job ID) |

---

## 6. Weaknesses and Insights

Owner: `modules/insights`, `workers/maintenance` · FR-MEM-03, FR-MEM-04

| ID | Rule |
|---|---|
| BR-6.1 | Aggregate non-suppressed, non-false-positive issues by `category` for the last 30 and 90 days and the previous 30 days |
| BR-6.2 | Trend: `up` if `count30d > prev30d × 1.2`; `down` if `count30d < prev30d × 0.8`; else `flat` |
| BR-6.3 | A category is "recurring" when it appears in ≥ 3 distinct scans in 90 days; only recurring categories are returned by `/insights/weaknesses` |
| BR-6.4 | Up to 3 examples per category: most recent issues, one per scan |
| BR-6.5 | Recomputed after each completed scan and after feedback (debounced); nightly full recompute |

---

## 7. Preferences

Owner: `modules/preferences` · FR-PREF-01–03

| Field | Default | Rule |
|---|---|---|
| `policy` | `balanced` | Applied to new scans unless overridden |
| `minSeverity` | `low` | Display filter only; never changes risk |
| `defaultLanguage` | `auto` | Prefills the editor language |
| `rulePacks` | all core packs | Sent to ML; at least one pack required |
| `theme` | `system` | Stored for the Web |
| `saveCode` | `false` | Applies to scans created after the change; turning it off does **not** delete existing `scan_sources` (the UI offers a separate "Delete stored code" action) |
| `prBot.minSeverity`, `prBot.maxInlineComments` | `medium`, 25 | PR bot (§11) |

| ID | Rule |
|---|---|
| BR-7.1 | Created lazily on first read; `PATCH` is a partial update; unknown fields rejected |
| BR-7.2 | Write-through: update Mongo, then delete `cs:mem:{uid}:prefs` |
| BR-7.3 | `DELETE /account/stored-code` deletes all of the user's `scan_sources` immediately; scans stay, with `codeStored` set to false |

---

## 8. Limits: Quotas, Rate Limits, Guests

Owner: `modules/quota`, `modules/ratelimit` · FR-SYS-04, FR-GST-01, FR-ADM-03

| ID | Rule |
|---|---|
| BR-8.1 | Daily quota counts **scans created** (snippet, rescan, upload, repo; not PR scans, which are owned by the bot): default 100/day † per user, from `user_limits.dailyQuota` when set |
| BR-8.2 | The quota day is UTC; counter `cs:quota:{uid}:{yyyymmdd}`; checked before work, incremented after success (a failed analysis doesn't consume quota); `QUOTA_EXCEEDED` includes `details.resetAt` |
| BR-8.3 | Cached results still create a scan and count toward quota (they appear in history) |
| BR-8.4 | Guests: 5 analyses per hashed IP per 24 h † (`GUEST_LIMIT_REACHED`); guest analyses never touch user quotas |
| BR-8.5 | Rate limits per tier ([API_SPECIFICATION §3](API_SPECIFICATION.md)). FR-SYS-04's 30 req/min applies to writes; reads use a higher tier because one page issues several reads (confirm under OQ-08) |
| BR-8.6 | Redis unavailable: rate limits fail **closed** for guests and **open** (logged, metric) for signed-in users; quotas fall back to a per-process counter |
| BR-8.7 | Admins are subject to the same limits on user endpoints |

---

## 9. Jobs: Uploads and Repository Scans

Owner: `modules/jobs`, `modules/uploads`, `workers/analysis` · FR-ANL-06–10, 13

| ID | Rule |
|---|---|
| BR-9.1 | Upload limits: ≤ 50 files or one ZIP; ZIP ≤ 10 MB compressed, ≤ 50 MB uncompressed, ratio ≤ 100:1, no absolute/`..` paths, symlinks or nested archives † (FR-ANL-06/07) |
| BR-9.2 | Only allow-listed extensions are analyzed (`.c .h .cc .cpp .cxx .hpp .py .js .mjs .cjs`); others are reported in `skippedFiles` with a reason |
| BR-9.3 | Repo scans: ≤ 500 files †; ignore `vendor/`, `node_modules/`, `dist/`, `build/`, `.git/`, minified files and user globs (FR-ANL-10) |
| BR-9.4 | Fairness: per user at most **1 running repo/upload job and 2 queued**; a 4th request ⇒ `CONFLICT` with `details.reason = "ACTIVE_JOB_LIMIT"` |
| BR-9.5 | Cancel: allowed for the owner while `queued` or `running`; sets the cancel flag; worker stops between batches (≤ 5 s target); scan ends `cancelled` with partial results kept |
| BR-9.6 | Retries: 3 attempts with exponential backoff; per-file errors don't fail the job (recorded in `files[i].error`, counted in `skippedFiles`) |
| BR-9.7 | Max job duration 30 min † ⇒ `JOB_TIMEOUT` |
| BR-9.8 | Progress events at least every 5 s while running ([API_CONTRACTS §5](../architecture/API_CONTRACTS.md)) |

---

## 10. Deletion and Retention

Owner: `modules/scans`, `modules/account`, `workers/maintenance` · FR-HIST-06, FR-AUTH-06, [DATABASE_SCHEMA §8](../architecture/DATABASE_SCHEMA.md)

| ID | Rule |
|---|---|
| BR-10.1 | Delete scan: transaction deleting issues, feedback (for that scan), `scan_sources`, scan; then Redis `cs:code:{scanId}`, recent list entry, dashboard cache, AI cache by scan; enqueue `purge-scan-cache` for embeddings |
| BR-10.2 | Delete account: `DELETE /account` requires body `{ "confirm": "delete my account" }`; enqueues `purge-user` (idempotent, ordered per DATABASE_SCHEMA §8); the final step calls the Web's internal purge route (HMAC) to remove identity and sessions; returns `202 { job }` |
| BR-10.3 | While a purge job runs, the user is added to the denylist so no new data is written |
| BR-10.4 | Retention sweeps (nightly): orphan issues (no scan, > 1 h), webhook deliveries > 30 d, events > 180 d, audit logs > 365 d (TTL indexes where possible) |

---

## 11. GitHub Integration and PR Bot

Owner: `modules/github`, `workers/pr-review` · FR-INT-01–04

| ID | Rule |
|---|---|
| BR-11.1 | Install `state` is a signed token with `userId` + nonce, valid 10 min, single use; the installation is linked to that user only after GitHub confirms it |
| BR-11.2 | A repository can be linked to one user at a time in this project (no teams) |
| BR-11.3 | PR events (`opened`, `synchronize`, `reopened`) enqueue `pr-scan` only if the repo is linked **and** `prBotEnabled` |
| BR-11.4 | Analyze only changed hunks plus enclosing functions (FR-INT-03) |
| BR-11.5 | Comment findings ≥ the owner's `prBot.minSeverity`; ≤ 25 inline comments †, the rest summarized; suppressed fingerprints are never commented |
| BR-11.6 | Exactly one summary comment per PR, found by the hidden marker `<!-- codesentinel:summary -->` and updated on new pushes (FR-INT-04) |
| BR-11.7 | PR scans are stored as scans with `source: "pr"` for the repo owner (visible in history) |

---

## 12. Exports

Owner: `modules/exports` · FR-EXP-01–03

| ID | Rule |
|---|---|
| BR-12.1 | Formats: JSON (API `Scan` schema, `include=all`), SARIF 2.1.0, PDF |
| BR-12.2 | Suppressed findings excluded unless `includeSuppressed=true` |
| BR-12.3 | Exports never include source code; SARIF locations use paths and ranges only |
| BR-12.4 | Filename: `codesentinel-{scanId}-{yyyymmdd}.{json|sarif|pdf}` |
| BR-12.5 | Exports of scans still running ⇒ `CONFLICT` |

---

## 13. Administration

Owner: `modules/admin` · FR-ADM-01–04, FR-MEM-05

| ID | Rule |
|---|---|
| BR-13.1 | Admins see metadata and aggregates only, never user code or individual findings' content |
| BR-13.2 | Every admin write (disable/enable, quota change, retry, discard, export) writes an `audit_logs` entry: actor, action, target, before/after, reason, requestId |
| BR-13.3 | Disabling a user: set `user_limits.disabled`, add to `cs:auth:deny`, set Better Auth `banned` (via Web internal route); requires a reason (≥ 5 chars) |
| BR-13.4 | An admin cannot disable themselves or remove the last admin |
| BR-13.5 | Feedback export (FR-MEM-05) includes code only for scans with `codeStored = true` |

---

## 14. AI Assistance (when flag `assist` is on)

Owner: `modules/assist` · FR-AI-01–12 · [GUARDRAILS](../ai/GUARDRAILS.md), [AI_COST_OPTIMIZATION](../ai/AI_COST_OPTIMIZATION.md)

| ID | Rule |
|---|---|
| BR-14.1 | No request containing user code goes to a provider without that user's consent for that provider (`AI_CONSENT_REQUIRED`) |
| BR-14.2 | Per-user daily and global monthly budgets enforced before the call; exceeded ⇒ deterministic explanation (`AI_BUDGET_EXCEEDED` only when no fallback exists) |
| BR-14.3 | AI output never changes a verdict, risk score, status or suppression |
| BR-14.4 | Every AI response is labelled AI-generated and logged as metadata only (no prompts/completions with code) |
| BR-14.5 | Any guardrail failure ⇒ fallback content, never partial unsafe output |

---

## 15. Rule Traceability

Tests reference rule IDs: `it("BR-5.3 suppression is per user", …)`. `pnpm test:trace` lists rules without tests; Must-requirement rules without tests block release ([TESTING_STRATEGY §8](../delivery/TESTING_STRATEGY.md)).
