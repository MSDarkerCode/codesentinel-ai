# ADR-0017: CodeBERT explanations with Integrated Gradients in a separate explain image

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-13, FR-RES-06, NFR-PERF-08, NFR-PORT-05 |

## Context

Token attributions for CodeBERT need gradients, which the INT8 ONNX model does not provide. Bundling PyTorch into the main ML image risks the image-size and memory budgets.

## Decision

Compute **Integrated Gradients** (Captum, 32 steps, PAD-token baseline) on the FP32 PyTorch model, limited to the **highest-scoring window** of the unit, results cached 7 days. Package this as a separate **`ml-explain`** image/process (PyTorch CPU wheel) behind the same ML API route (`/v1/explain` proxied or served by a dedicated worker). If memory is tight, fall back to **occlusion** (leave-one-line-out) on the ONNX model. SHAP for tree models stays in the main image (cheap).

## Alternatives Considered

- Attention weights: cheap but weak explanations.
- Occlusion only: works with ONNX but slower for long units and coarser.
- PyTorch in the main image: larger image and memory.

## Consequences

- (+) Faithful token attributions; main inference image stays small.
- (−) One more deployable process (still part of the ML service).

## Related

[SYSTEM_DESIGN §7.4](../SYSTEM_DESIGN.md), [DEPENDENCIES §5](../DEPENDENCIES.md)
