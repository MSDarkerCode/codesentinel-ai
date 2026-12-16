# ADR-0013: GitHub App for repository access and PR reviews

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-06, FR-INT-01–04, SP-02 |

## Context

Repo scans and PR comments need repository access. Asking users for personal access tokens is unsafe; OAuth App tokens are broad and user-bound.

## Decision

Register a **GitHub App** with Contents: read, Pull requests: read & write, Metadata: read, and events `pull_request`, `installation`, `installation_repositories`. Users install it on chosen repositories; the Gateway links installations to users via a signed `state`. API calls use short-lived installation tokens. Webhooks are verified (HMAC) and deduplicated by delivery ID.

## Alternatives Considered

- OAuth App + user token: broader permissions, tokens tied to a user.
- Personal access tokens: unsafe to collect.

## Consequences

- (+) Least privilege, per-repository consent, built-in webhooks.
- (−) More setup (App registration, private key management).

## Related

[INTEGRATIONS §3](../INTEGRATIONS.md), [AUTHENTICATION §7](../AUTHENTICATION.md)
