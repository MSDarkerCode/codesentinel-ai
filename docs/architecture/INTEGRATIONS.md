# Integrations: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-12 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [AUTHENTICATION](AUTHENTICATION.md) · [SECURITY](SECURITY.md) · [DEPENDENCIES](DEPENDENCIES.md) · [requirements/CONSTRAINTS](../requirements/CONSTRAINTS.md) |

> Provider limits, prices and policies change. Every limit below is marked **(verify)** and must be checked against the provider's current documentation before relying on it (C-BUD-02).

---

## 1. Integration Inventory

| # | Integration | Type | Used by | Release | Criticality |
|---|---|---|---|---|---|
| I-1 | **Google Identity** (OAuth 2.0 / OIDC) | Identity provider | Web | R1 | Critical (sign-in) |
| I-2 | **GitHub App** (REST API + webhooks) | Source code & PR platform | Gateway API + Worker | R2 | High (R2 features) |
| I-3 | **MongoDB Atlas** | Managed database (+ Vector Search) | Web, Gateway | R1 | Critical |
| I-4 | **Managed Redis** | Cache, queue, pub/sub | Web, Gateway | R1 | Critical |
| I-5 | **Vercel** | Web hosting | Web | R1 | Critical |
| I-6 | **Container host** | Gateway, Worker, ML hosting | Backend | R1 | Critical |
| I-7 | **Observability backend** | Traces, metrics, logs | All | R1 | Medium |
| I-8 | **Uptime monitor** | External probes | — | R1 | Medium |
| I-9 | **Hugging Face Hub** | Base model + tokenizer download | ML research (offline) | R1 (training) | Low at runtime (none) |
| I-10 | **Dataset sources** (Devign / CodeXGLUE, Big-Vul) | Training data | ML research (offline) | R1 (training) | Low at runtime |
| I-11 | **Anthropic API** (Claude) | LLM assistance (Phase 3) | Gateway | R2/R3 (flag `assist`) | Medium (deterministic fallbacks) |
| I-12 | **Atlas Embedding & Reranking API** (Voyage) | Embeddings, reranking | Gateway, KB ingest | R2/R3 | Medium (local fallback) |

---

## 2. I-1 Google Identity

| Item | Detail |
|---|---|
| Purpose | User sign-in (FR-AUTH-01) |
| Protocol | OIDC Authorization Code + PKCE via Better Auth's Google provider |
| Scopes | `openid email profile` |
| Endpoints | Google's discovery document (authorization, token, JWKS); managed by Better Auth |
| Config | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`; redirect `https://<domain>/api/auth/callback/google` |
| Data shared with us | `sub`, email, `email_verified`, name, picture |
| Data we send | None beyond the OAuth request |
| Limits / policy | Consent screen: testing status limits sign-in to listed test users; production with basic scopes needs app info and a privacy policy **(verify)** |
| Failure mode | Google unavailable → new sign-ins fail with a friendly message; existing sessions continue |
| Testing | Mock OIDC provider in E2E; one manual test per environment |

---

## 3. I-2 GitHub App

### 3.1 App configuration

| Setting | Value |
|---|---|
| App type | GitHub App (not OAuth App) ([ADR-0013](ADR/0013-github-app-integration.md)) |
| Repository permissions | **Contents: Read**, **Pull requests: Read & write**, **Metadata: Read** |
| Account permissions | None |
| Subscribed events | `pull_request`, `installation`, `installation_repositories` |
| Webhook URL | `https://api.<domain>/webhooks/github` |
| Webhook secret | `GITHUB_WEBHOOK_SECRET` |
| Setup URL (post-install) | `https://api.<domain>/api/v1/integrations/github/callback` (with `state`) |
| Installable by | Any account (public app) or "only on this account" during beta |

### 3.2 REST endpoints used

| Purpose | Endpoint |
|---|---|
| App → installation token | `POST /app/installations/{installation_id}/access_tokens` |
| List repos of installation | `GET /installation/repositories` |
| Branches | `GET /repos/{owner}/{repo}/branches` |
| Resolve ref → commit | `GET /repos/{owner}/{repo}/commits/{ref}` |
| File tree | `GET /repos/{owner}/{repo}/git/trees/{tree_sha}?recursive=1` |
| File contents | `GET /repos/{owner}/{repo}/git/blobs/{file_sha}` (or archive download for large scans) |
| Repo archive (preferred for > 100 files) | `GET /repos/{owner}/{repo}/tarball/{ref}` |
| PR files + patches | `GET /repos/{owner}/{repo}/pulls/{pull_number}/files` |
| Summary comment | `POST /repos/{owner}/{repo}/issues/{issue_number}/comments`, `PATCH /repos/{owner}/{repo}/issues/comments/{comment_id}` |
| Inline review | `POST /repos/{owner}/{repo}/pulls/{pull_number}/reviews` |

### 3.3 Operational rules

| Rule | Detail |
|---|---|
| Rate limits | Installation tokens have hourly request limits **(verify)**; track `x-ratelimit-remaining`; when low, delay jobs until `x-ratelimit-reset` (`GITHUB_RATE_LIMITED`) |
| Secondary rate limits | Serialize comment creation per installation; respect `Retry-After` |
| Conditional requests | Cache ETags for trees and branches (304 responses are cheaper) |
| Blob cache | Skip re-fetching blobs whose SHA was analyzed under the same model set (cache key = blob SHA) |
| Size caps | Files > 1 MB skipped; repo cap 500 files (FR-ANL-10) |
| PR comment volume | ≤ 25 inline comments per review †; the rest summarized |
| Installation removed | `installation.deleted` → delete `github_installations` + `repo_links`; existing scans kept |
| Private repos | Supported through the installation's permissions; code handling per [ADR-0014](ADR/0014-source-code-retention.md) |

### 3.4 Webhook processing contract

1. Read the raw body (≤ 25 MB) → verify `X-Hub-Signature-256` (`@octokit/webhooks` `verify`).
2. Insert `webhook_deliveries {_id: X-GitHub-Delivery}`; duplicate key → `200` and stop.
3. Route by event/action ([API_SPECIFICATION §7](API_SPECIFICATION.md)); enqueue jobs; respond `202` in < 10 s.
4. Mark `processed: true` after enqueue.

---

## 4. I-3 MongoDB Atlas

| Item | Detail |
|---|---|
| Purpose | Long-term memory, identity, vector search |
| Region | Mumbai (or nearest available to users and the container host) |
| Tier | Free cluster for S0/S1; paid for S2 ([SCALABILITY §5](SCALABILITY.md)) |
| Access | Separate DB users: `cs_web`, `cs_gateway`, `cs_ingest`; IP access list; TLS |
| Features used | Replica-set transactions, TTL indexes, text index, aggregation, **Atlas Vector Search** (R2) |
| Limits | Free-tier storage, connections, and Vector Search index counts **(verify)** (A-13, A-15) |
| Backups | Tier-dependent snapshots; otherwise scheduled `mongodump` (NFR-AVL-08) |
| Failure mode | Writes fail → `DEPENDENCY_UNAVAILABLE`; guest analysis still works ([ERROR_HANDLING §6](ERROR_HANDLING.md)) |

---

## 5. I-4 Managed Redis

| Item | Detail |
|---|---|
| Purpose | Cache, rate limits, quotas, BullMQ, pub/sub, session secondary storage |
| Requirements | Redis protocol compatibility incl. **Lua scripts, pub/sub, blocking commands** (BullMQ); TLS; `noeviction` for the queue DB |
| Candidates | Providers with a free tier that support these features **(verify)**; some HTTP-only or serverless Redis offerings do **not** support BullMQ's blocking commands, so they must be checked |
| Region | Same as the container host |
| Limits | Memory, max connections, commands/day **(verify)** |
| Failure mode | Per [ERROR_HANDLING §6](ERROR_HANDLING.md): cache bypass, jobs unavailable, sessions from MongoDB |

---

## 6. I-5 Vercel and I-6 Container Host

| Item | Vercel (Web) | Container host (Gateway, Worker, ML) |
|---|---|---|
| Purpose | Next.js hosting, CDN | Long-running containers with private networking |
| Plan | Hobby (non-commercial) **(verify terms)** | Render free (OQ-09, [ADR-0021](ADR/0021-hosting-topology.md)); ₹0, no card (D-010) |
| Region | Mumbai (`bom1`) where available | Singapore (nearest Render region to Mumbai) |
| Requirements | Node 26 runtime support (fallback: Node 24 LTS) | Hosted ML lite profile (trees + rules, CodeBERT off): container peak ≤ 450 MiB in 512 MiB, 1 worker. Full profile (CodeBERT) runs locally: ≤ 2 GB. ML is public behind the service JWT (Render free has no inbound private network); acceptable cold start (≈ 23 s measured); Docker images; secrets store; health checks |
| Limits | Function duration and body size limits **(verify)** → uploads and SSE bypass the Web (C-TEC-11) | Sleeps after 15 min without inbound traffic; 750 free hours a month per workspace, shared by all free services; restarts at any time; no persistent disk |
| Deploy | Git integration on `main` | GitHub Actions builds images → registry → deploy |

---

## 7. I-7 Observability and I-8 Uptime

| Item | Detail |
|---|---|
| Protocol | OTLP/HTTP for traces, metrics, logs |
| Backend | Managed Grafana-compatible stack with a free tier, or self-hosted for local ([ADR-0023](ADR/0023-observability-stack.md)) |
| Data sent | Operational data only (D5); no code or PII ([DATA_FLOW §10](DATA_FLOW.md)) |
| Limits | Ingest volume and retention **(verify)**; sampling keeps volume small |
| Uptime | External HTTP probes of `web /api/health` and `gateway /healthz` every 5 min; alerts by email/push |
| Failure mode | Telemetry export failures are dropped silently (never block requests) |

---

## 8. I-9 Hugging Face Hub and I-10 Datasets (offline)

| Item | Detail |
|---|---|
| Base model | `microsoft/codebert-base` (weights + tokenizer) downloaded during training; the fine-tuned artefacts are stored in the model registry and **baked into the ML image**, so there is no runtime dependency |
| Datasets | Devign (CodeXGLUE defect detection) and Big-Vul, per [ADR-0011](ADR/0011-datasets-and-splits.md) |
| Licences | Recorded in `THIRD_PARTY_NOTICES` and model cards; raw data not redistributed (C-BUS-04) **(verify each)** |
| Reproducibility | Dataset revision hashes and download scripts committed in `ml-research/` |

---

## 9. I-11 LLM Provider and I-12 Embeddings (Phase 3)

> **Updated in Phase 3:** the provider is Anthropic (Claude Haiku 5.5 / Sonnet 5.5) and embeddings come from Voyage via the Atlas API. See [LLM_SPECIFICATION](../ai/LLM_SPECIFICATION.md), [EMBEDDING_STRATEGY](../ai/EMBEDDING_STRATEGY.md), [MODEL_FALLBACK](../ai/MODEL_FALLBACK.md). The original R3 notes below still apply.

### Original notes (R3, optional)

| Item | Detail |
|---|---|
| Purpose | "Explain & suggest fix" (FR-OPT-01) |
| Status | Deferred (OQ-19); flag `llmFix=off` |
| Preconditions | Explicit per-request consent dialog before code leaves the platform (NFR-PRIV-06); provider must not train on submitted data **(verify terms)**; cost cap |
| Interface | Gateway module `llm/` with one function `suggestFix(unitCode, finding) → {explanation, patch}` behind an interface, so providers can be swapped |
| Output handling | Rendered as text/diff; never auto-applied; labelled "AI-generated" |

---

## 10. Integration Testing Matrix

| Integration | Unit tests | Integration tests | Manual / staging |
|---|---|---|---|
| Google | Better Auth config validation | Mock OIDC provider (Playwright) | Real sign-in per environment |
| GitHub | Payload parsers, comment builders | Recorded fixtures (nock/msw) + signature tests | Install on a test repo; open a PR |
| MongoDB | Repositories with mocked models | Testcontainers `mongo:8` | Index `explain()` on staging data |
| Redis | Key builders, Lua script logic | Testcontainers `redis:8` (BullMQ, pub/sub) | Provider compatibility check (blocking commands) |
| Vercel / host | — | — | Smoke tests after each deploy |
| Observability | Redaction tests | Local collector in Compose | Trace spans visible in backend |
