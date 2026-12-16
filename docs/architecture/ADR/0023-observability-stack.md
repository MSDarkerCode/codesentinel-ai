# ADR-0023: OpenTelemetry + Prometheus-style metrics + JSON logs

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | NFR-OBS-01–05, OBJ-1 |

## Context

Diagnosing a three-service system needs correlated traces, metrics and logs without vendor lock-in or cost.

## Decision

Instrument all services with **OpenTelemetry** (W3C trace context propagated Web → Gateway → ML; worker spans linked via job data), **Prometheus-format metrics** (prom-client / prometheus-client) and **JSON logs** (pino / structlog) with trace IDs and strict redaction. Locally: Collector + Jaeger + Prometheus + Grafana via Compose. Production: OTLP to a managed backend with a free tier (selected in P8 after checking limits), plus an external uptime monitor.

## Alternatives Considered

- Vendor-specific SDKs: lock-in.
- Logs only: no latency breakdown across services.

## Consequences

- (+) Portable; one trace explains a slow request (QAS-9).
- (−) Instrumentation setup per runtime; sampling needed to stay within free-tier ingest.

## Related

[LOGGING_MONITORING](../LOGGING_MONITORING.md)
