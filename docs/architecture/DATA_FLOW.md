# Data Flow: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-06 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [API_SPECIFICATION](API_SPECIFICATION.md) · [DATABASE_SCHEMA](DATABASE_SCHEMA.md) · [SECURITY](SECURITY.md) |

---

## 1. Data Classification

| Class | Examples | Where it may live | Handling |
|---|---|---|---|
| **D1 Secret** | OAuth client secret, JWT signing keys, GitHub App private key, DB passwords | Host secret stores; `jwks` (encrypted private key) | Never logged; rotated ([SECURITY §7](SECURITY.md)) |
| **D2 Personal** | Name, email, avatar, Google account ID, IP address (rate limiting) | MongoDB identity collections; Redis counters (IP) | Minimized; deleted on request; hashed in logs and analytics |
| **D3 User code** | Snippets, uploaded files, repo files, PR diffs | In memory during processing; Redis (≤ 24 h transient, ≤ 1 h uploads); MongoDB `scan_sources` **only with opt-in** | Never logged; never sent to third parties (except the R3 LLM feature with explicit consent) |
| **D4 Derived results** | Scores, findings, fingerprints, risk, embeddings | MongoDB, Redis cache | Owned by the user; deleted with scan/account |
| **D5 Operational** | Request IDs, latencies, error codes, queue depth | Logs, metrics, traces | No D2 (raw) or D3 content |
| **D6 Public / reference** | Model weights, rule packs, corpus snippets | Container image, `corpus_units` | Licence-checked (C-BUS-04/05) |

---

## 2. Context Data-Flow Diagram (Level 0)

```mermaid
flowchart LR
    U([User / Guest])
    G[[Google]]
    GH[[GitHub]]
    CS((CodeSentinel AI))
    O[[Observability backend]]

    U -- "code (D3), actions, feedback" --> CS
    CS -- "results (D4), history" --> U
    U -- "consent" --> G
    G -- "identity claims (D2)" --> CS
    GH -- "repo files, PR diffs (D3), events" --> CS
    CS -- "PR comments (D4)" --> GH
    CS -- "telemetry (D5)" --> O
```

### 2.1 Trust boundaries

| Boundary | Between | Controls |
|---|---|---|
| TB-1 Internet ↔ Web | Browser and Vercel | TLS, cookies (HttpOnly, Secure, SameSite=Lax), CSP |
| TB-2 Internet ↔ Gateway | Browser (SSE/uploads), GitHub and Gateway | TLS, short-lived tokens, HMAC, rate limits |
| TB-3 Web ↔ Gateway | Two services across the internet | TLS + JWT (JWKS, `aud`, `exp` 5 min) |
| TB-4 Gateway ↔ ML | Private network | Service JWT, no public ingress |
| TB-5 Services ↔ Data | Services and managed DB/Redis | TLS, per-service credentials, IP allow-lists where supported |

---

## 3. Sign-In Flow (UC-01)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web (Better Auth)
    participant G as Google
    participant M as MongoDB
    participant R as Redis

    B->>W: POST /api/auth/sign-in/social {provider: google, callbackURL}
    W->>M: store verification (state, PKCE verifier)
    W-->>B: 302 to Google (state, code_challenge, nonce, scope=openid email profile)
    B->>G: consent
    G-->>B: 302 /api/auth/callback/google?code&state
    B->>W: callback
    W->>M: load + delete verification (state check)
    W->>G: exchange code + code_verifier
    G-->>W: id_token (+ access token)
    W->>W: verify id_token (iss, aud, exp, nonce, email_verified)
    W->>M: upsert user + account (google sub); create session
    W->>R: cache session (secondary storage)
    W-->>B: Set-Cookie session (HttpOnly) → redirect callbackURL
```

**Data written:** `user` (D2), `account` (D2), `session`. **Not stored:** Google refresh tokens beyond what Better Auth requires for basic sign-in.

---

## 4. Snippet Analysis Flow (UC-02)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web BFF
    participant A as Gateway API
    participant R as Redis
    participant ML as ML Service
    participant M as MongoDB

    B->>W: POST /api/bff/analyze {code, language} + Idempotency-Key
    W->>W: get session → mint gateway JWT (5 min)
    W->>A: POST /api/v1/analyze (Bearer JWT, X-Request-Id, traceparent)
    A->>A: verify JWT (JWKS) · denylist · rate limit · quota · idempotency · validate
    A->>A: normalize code → sha256 → cache key (+ model set)
    A->>R: GET cs:cache:an:…
    alt cache miss
        A->>ML: POST /v1/analyze (service JWT)
        ML->>ML: detect → parse → segment → rules → features → 3 models → calibrate → ensemble → risk
        ML-->>A: units + findings + scores
        A->>R: SET cache (7 d)
    else cache hit
        R-->>A: cached ML result
    end
    A->>R: GET prefs, SMEMBERS suppression set
    A->>A: personalize (policy thresholds, min severity, suppression)
    A->>M: insertMany issues → insert scan (completed)
    opt saveCode
        A->>M: insert scan_sources
    end
    A->>R: SET cs:code:{scanId} (24 h) · LPUSH recent · DEL dashboard cache
    A-->>W: 200 {scan}
    W-->>B: 200 → render markers, panels, charts
```

**Degraded branch:** if the ML call fails with a circuit-open, connection or 503 error, the Gateway runs `fallbackRules`, skips the cache write, sets `degraded: true` and continues from "personalize".

**Guest branch:** no JWT; per-IP guest limit; skips every MongoDB write and the recent/code keys; the response has `persisted: false`.

---

## 5. Upload and Repository Scan Flow (UC-03, UC-04)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web BFF
    participant A as Gateway API
    participant Q as Redis (BullMQ)
    participant K as Worker
    participant GH as GitHub
    participant ML as ML
    participant M as MongoDB
    participant P as Redis Pub/Sub

    B->>W: request upload token / start repo job
    W->>A: POST /uploads/token  or  POST /jobs {repoId, ref, confirm:true}
    A->>M: insert scan (status=queued)
    A->>Q: add job (analysis queue)
    A-->>B: 202 {jobId, scanId}  (via BFF; uploads go browser → Gateway directly)
    B->>W: POST /jobs/{id}/stream-token
    W->>A: (BFF) issue stream token
    B->>A: GET /jobs/{id}/events?st=… (SSE)
    A->>P: SUBSCRIBE cs:job:{id}:ev; send catch-up state
    Q->>K: deliver job
    K->>M: scan.status = running
    alt repo
        K->>GH: get tree (ref) → filter → fetch blobs (installation token)
    else upload
        K->>Q: read cs:upload:{id} → unzip safely in memory/temp
    end
    loop batches (≤ 32 units)
        K->>ML: POST /v1/analyze/batch
        ML-->>K: results
        K->>M: bulk upsert issues; update file summaries
        K->>P: PUBLISH progress / partial
        P-->>A: event
        A-->>B: SSE event
    end
    K->>M: scan summary + status=completed
    K->>Q: enqueue maintenance/aggregate-weaknesses
    K->>P: PUBLISH completed
    A-->>B: SSE completed → navigate to scan
```

**Code lifetime:** upload bytes live ≤ 1 h in Redis (or a temp volume) and are deleted when the job finishes. Repo file contents exist only in worker memory during the batch, unless the user opted in to saving code. In that case only files with issues are saved (`scan_sources`).

---

## 6. Pull-Request Review Flow (UC-05)

```mermaid
sequenceDiagram
    autonumber
    participant GH as GitHub
    participant A as Gateway (webhooks)
    participant M as MongoDB
    participant Q as BullMQ
    participant K as Worker
    participant ML as ML

    GH->>A: POST /webhooks/github (pull_request.synchronize)
    A->>A: verify X-Hub-Signature-256 (raw body, constant time)
    A->>M: insert webhook_deliveries {_id: deliveryId} (dup → 200)
    A->>M: find repo_link (prBotEnabled?)
    A->>Q: add pr-scan job
    A-->>GH: 202
    Q->>K: job
    K->>GH: list PR files + patches; get head contents
    K->>ML: /v1/segment (changed files) → map hunks → units
    K->>ML: /v1/analyze/batch (changed units only)
    K->>M: insert scan(source=pr) + issues
    K->>GH: update/create summary comment (marker) + review with inline comments
```

---

## 7. Feedback and Memory Flow (UC-09, UC-08)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Gateway (via BFF)
    participant M as MongoDB
    participant R as Redis
    participant K as Worker

    B->>B: optimistic UI update (hide issue, show Undo)
    B->>A: PUT /issues/{id}/feedback {verdict:false_positive}
    A->>M: txn: upsert feedback; issues.status=false_positive; upsert suppressions
    A->>R: SADD cs:mem:{uid}:supp fingerprint; DEL dashboard cache
    A->>K: enqueue aggregate-weaknesses(uid) (debounced 30 s)
    A-->>B: 200
    K->>M: aggregate issues by category (30d/90d, excluding FP/suppressed) → upsert weaknesses
```

**Memory read path (dashboard):** `cs:mem:{uid}:recent` (Redis) → if empty, `scans` query → rebuild list. `cs:dash:{uid}:{range}` (5 min) → else aggregation over `scans` + `weaknesses`.

---

## 8. Explanation Flow (UC-07)

1. Browser → BFF → Gateway `POST /issues/{id}/explain`.
2. Gateway loads the issue and unit → needs the unit code: `cs:code:{scanId}` (Redis) → `scan_sources` (opt-in) → else `EXPLAIN_UNAVAILABLE` ("Paste the code again to see explanations").
3. Gateway checks `cs:cache:ex:{unitHash}:{model}:{ver}` per model.
4. On a miss → ML `POST /v1/explain` (SHAP from feature vectors; IG from the lazily loaded PyTorch model).
5. Gateway caches (7 d) and returns. Code is sent to ML only for this call and is not stored by ML.

---

## 9. Account Deletion Flow (UC-16)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web
    participant A as Gateway
    participant K as Worker
    participant M as MongoDB
    participant R as Redis

    B->>W: confirm deletion (typed email)
    W->>A: DELETE /api/v1/account
    A->>R: SADD cs:auth:deny uid (blocks further API use immediately)
    A->>K: enqueue purge-user(uid)
    A-->>W: 202 {purgeId}
    W->>W: revoke all sessions (Better Auth)
    K->>M: delete domain data in order (DATABASE_SCHEMA §8), checkpointed
    K->>R: DEL cs:mem:{uid}:*, cs:quota:{uid}:*, cs:code:{scanIds}
    K->>M: audit_logs {action: account.delete}
    K->>W: POST /api/internal/purge-identity (signed) → delete user/account/session
    W-->>B: confirmation page
```

If any step fails, the job retries (5 attempts, exponential backoff); progress is checkpointed so completed steps are not repeated. The deadline is NFR-PRIV-02 (≤ 24 h).

---

## 10. Data in Telemetry

| Signal | Allowed | Forbidden |
|---|---|---|
| Logs | request ID, trace ID, route, status, latency, error code, hashed user ID, language, unit counts, model set | code, messages that quote code, email, name, tokens, cookies, full IP (truncated /24 allowed) |
| Metrics labels | service, route template, status class, model name, language, queue | user IDs, scan IDs (high cardinality) |
| Traces | span names, durations, attributes as for logs | request/response bodies |
| Analytics events | event name, hashed user, coarse properties | code, PII |

Enforced by logger redaction paths and code review ([LOGGING_MONITORING §3](LOGGING_MONITORING.md)).

---

## 11. Data Residency and Third Parties

| Third party | Data received | Purpose |
|---|---|---|
| Google | Sign-in request (no code) | Identity |
| GitHub | PR comments (findings text, no extra code beyond what is in the repo) | PR bot |
| MongoDB Atlas | D2, D4, opt-in D3 | Storage |
| Redis provider | D3 transient, D4 cache, counters | Cache/queue |
| Vercel | HTTP traffic, cookies | Web hosting |
| Container host | All service traffic | Compute |
| Observability provider | D5 only | Monitoring |
| LLM provider (R3, opt-in) | Unit code + finding (after explicit consent) | Fix suggestion |

All primary data services are placed in one region, India where available (C-OPS-02).
