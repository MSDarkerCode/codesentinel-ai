# ADR-0009: CPU inference with ONNX Runtime and INT8 quantization

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-TEC-04, C-TEC-05, NFR-PERF-01/03, NFR-ML-04 |

## Context

Production has no GPU budget. CodeBERT (≈125M parameters) in FP32 PyTorch is slow and memory-heavy on 2 vCPU.

## Decision

Export the fine-tuned CodeBERT classifier to **ONNX** (Optimum) and apply **dynamic INT8 quantization**. Serve with **ONNX Runtime CPU** sessions created once per worker (`intra_op_num_threads=1`, full graph optimization), batching windows per request. Tree models run natively (XGBoost, scikit-learn). Acceptance gates: INT8 F1 within 2 points of FP32 (NFR-ML-04) and p95 per-window latency target (NFR-PERF-03), measured in the benchmark report.

## Alternatives Considered

- PyTorch eager on CPU: slower, larger memory.
- TorchServe / Triton: too heavy for the host size.
- Distilled/smaller model: a fallback if A-09 fails, keeping CodeBERT for embeddings.

## Consequences

- (+) Faster, smaller, no GPU; fits 2 workers in 4 GB.
- (+) Runtime image need not include PyTorch (see ADR-0017).
- (−) Export/quantization step adds pipeline complexity; opset and runtime versions must be pinned together.

## Related

[SYSTEM_DESIGN §7](../SYSTEM_DESIGN.md), [SCALABILITY §3](../SCALABILITY.md), [DEPENDENCIES §2](../DEPENDENCIES.md)
