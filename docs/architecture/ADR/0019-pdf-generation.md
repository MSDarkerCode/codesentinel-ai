# ADR-0019: PDF reports generated with PDFKit in the Gateway

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-22, FR-EXP-03, NFR-PORT-05 |

## Context

PDF export needs a summary, an issue table and a model comparison. Headless-browser rendering produces the nicest output but adds a large browser dependency to an image.

## Decision

Generate PDFs with **PDFKit**, streamed from the Gateway: cover summary (title, date, risk hero, model set), severity counts, issue table (paginated), model comparison table, footer with disclaimer and request ID. Fonts: Inter and JetBrains Mono embedded (OFL).

## Alternatives Considered

- Headless Chromium rendering of a print page: heavy image, more memory.
- Client-side PDF (browser print): inconsistent output.

## Consequences

- (+) Small dependency; deterministic output; streaming.
- (−) Layout coded by hand; charts drawn as simple tables/bars.

## Related

[SYSTEM_DESIGN §4.9](../SYSTEM_DESIGN.md)
