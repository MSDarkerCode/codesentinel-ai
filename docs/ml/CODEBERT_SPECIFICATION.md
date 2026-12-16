# CodeBERT Specification

| Field | Value |
|---|---|
| Document ID | ML-05 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | Training: `ml-research/train/codebert.py`, `notebooks/codebert_finetune.ipynb` · Export: `ml-research/export/` · Serving: `apps/ml/app/models/codebert_onnx.py`, `app/pipeline/tokenize.py` · IG: `app/explain_worker/ig_codebert.py` |
| Related | [ML_MODEL_SPECIFICATION §5](ML_MODEL_SPECIFICATION.md) · [DATA_PREPROCESSING §7](DATA_PREPROCESSING.md) · [MODEL_TRAINING §4](MODEL_TRAINING.md) · [MODEL_COMPARISON](MODEL_COMPARISON.md) · [ADR-0009](../architecture/ADR/0009-cpu-inference-onnx-int8.md) · [ADR-0017](../architecture/ADR/0017-codebert-attribution.md) · FR-ML-04 |

Values are starting points; final values come from logged runs (C-BUS-07).

---

## 1. Role in the Ensemble

CodeBERT reads the function's **tokens** and learns patterns that rules and hand-made features miss. It is the strongest single learned model with a published baseline on Devign (CodeXGLUE accuracy 62.08%), and the slowest one, so its runtime is shaped by the CPU budget (NFR-PERF-03).

---

## 2. Architecture

| Item | Value |
|---|---|
| Base checkpoint | `microsoft/codebert-base` (RoBERTa-base: 12 layers, hidden 768, 12 heads, FFN 3,072, ~125 M parameters) |
| Tokenizer | Byte-level BPE (RoBERTa), vocabulary 50,265; special tokens `<s>` (CLS), `</s>` (SEP), `<pad>` |
| Head | `RobertaForSequenceClassification`: dropout 0.1 → dense 768 → tanh → dropout → linear 768 → 2 on `<s>` |
| Output | Logits `[l0, l1]`; `p_raw = softmax(l)[1]`; calibrated `p_cal = softmax(l / T)[1]` |
| Max length | 512 positions incl. `<s>` and `</s>` |

---

## 3. Input Pipeline (tokenize + windows)

| Step | Rule |
|---|---|
| Text | Model input text from [DATA_PREPROCESSING §7](DATA_PREPROCESSING.md) |
| Tokenize | `tokenizer(text, add_special_tokens=False)` once per unit |
| Windows | Content length 510 tokens per window, **stride 256** (overlap 254); each window = `<s>` + 510 tokens + `</s>`, padded to the batch's longest window |
| Cap | ≤ 8 windows per unit (covers ~2,300 tokens); longer units use the first 8 and set `windows_truncated` |
| Request cap | ≤ 128 windows per request; beyond that units are scored in length order until the cap, remaining get `null` (reason `WINDOW_BUDGET`) |
| Unit score | `p_unit = max over windows` (FR-ML-04); the arg-max window index is returned for IG |
| Batching | Windows of all units are sorted by length and run in batches of 8 to reduce padding |

Training uses the **first window only** (CodeXGLUE-comparable). The max-over-windows choice is validated by ablation E-10 ([MODEL_EVALUATION §4](MODEL_EVALUATION.md)).

```python
# app/pipeline/tokenize.py (sketch)
def windows(ids: list[int], size=510, stride=256, cap=8) -> list[list[int]]:
    if len(ids) <= size:
        return [ids]
    starts = list(range(0, len(ids) - size + 1, stride))
    if starts[-1] + size < len(ids):
        starts.append(len(ids) - size)                 # last window ends at the final token
    return [ids[s:s + size] for s in starts[:cap]]
```

---

## 4. Training Configuration

| Item | Value |
|---|---|
| Framework | PyTorch 2.15 + Transformers 5.27 `Trainer` (or a plain loop with the same settings) |
| Hardware | Free GPU notebook (T4-class, 16 GB) via T-HUM-007; resumable |
| Optimizer | AdamW, lr 2e-5 (grid {1e-5, 2e-5, 3e-5}), weight decay 0.01, betas (0.9, 0.999), eps 1e-8 |
| Schedule | Linear decay with 10% warm-up |
| Batch | 8 per device × 4 gradient accumulation = 32 effective |
| Epochs | ≤ 5, early stopping on validation F1 (patience 1), evaluate every epoch |
| Precision | fp16 autocast |
| Loss | Cross-entropy; S-B setup uses class weights `w1 = neg/pos` (or negative undersampling to 1:3, chosen on validation) |
| Seed | 42 (`transformers.set_seed`) |
| Checkpoints | Every 500 steps + best-by-F1; saved to the notebook's persistent drive; resume from the latest |
| Logged | Loss curves, valid F1/accuracy/AUC per epoch, lr, GPU time, data version, commit (MLflow) |

Expected GPU time (estimate to verify in S3): ~20–30 min per epoch on Devign-only S-A; S-B is ~8× larger, so S-B may need subsampling of Big-Vul negatives to fit free quotas (A-06).

---

## 5. Export and Quantization

| Step | Tool | Acceptance |
|---|---|---|
| ONNX export | `optimum` exporter (or `torch.onnx.export`), opset ≥ 17, inputs `input_ids`, `attention_mask` (int64), dynamic axes batch and sequence, output `logits` | Loads in ORT 1.32 |
| Parity | `export/parity.py`: 200 validation windows, PyTorch vs ONNX FP32 | max \|Δlogit\| ≤ 1e-3 |
| Quantization | `onnxruntime.quantization.quantize_dynamic(weight_type=QInt8)` on MatMul/Gemm (`per_channel=True`) | F1 drop ≤ 2 points vs FP32 on validation (NFR-ML-04) |
| Optimization | ORT graph optimizations at load time (`ORT_ENABLE_ALL`); no offline transformer fusion unless it passes parity | — |
| Size | INT8 ≈ 125–130 MB (estimate; record actual) | Fits image budget |

If INT8 fails the 2-point gate: try `per_channel=False` or exclude the classifier head from quantization; if still failing, ship FP32 ONNX and record the latency impact (A-09).

---

## 6. Calibration

Temperature scaling fitted on the **deployed INT8 model's** validation logits: minimize NLL over `T ∈ [0.05, 10]` (L-BFGS on `log T`). Stored as `codebert/{version}/temperature.json` `{ "T": …, "ece_before": …, "ece_after": … }`.

---

## 7. Serving Runtime

```python
# app/models/codebert_onnx.py (sketch)
opts = ort.SessionOptions()
opts.intra_op_num_threads = settings.ORT_THREADS            # 1 per worker
opts.inter_op_num_threads = 1
opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
opts.enable_mem_pattern = True
session = ort.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])

def predict(batch_ids: np.ndarray, batch_mask: np.ndarray) -> np.ndarray:    # (B, L) int64
    logits = session.run(["logits"], {"input_ids": batch_ids, "attention_mask": batch_mask})[0]
    return logits                                                             # temperature applied by calibrate.py
```

| Item | Value |
|---|---|
| Warm-up | 3 dummy batches at startup (lengths 64, 256, 512) before `/readyz` turns ready |
| Budget | p95 ≤ 250 ms per 512-token window on 2 vCPU (NFR-PERF-03); measured by `bench/bench_inference.py` |
| Memory | ≈ 130–160 MB per worker (session + tokenizer) |
| Failure | ORT exception for a batch ⇒ those units get `codebert: null`, `skipped: ["codebert"]`; ensemble re-normalizes ([INFERENCE_PIPELINE §5](INFERENCE_PIPELINE.md)) |
| Thread safety | One session per worker process; `run()` is called from the inference executor (one call at a time per worker) |

---

## 8. Explanations (Integrated Gradients)

| Item | Value (ADR-0017) |
|---|---|
| Model | FP32 PyTorch checkpoint of the same version (`codebert/{version}/pytorch/`) loaded only in `ml-explain` |
| Target | Logit of class 1 on the **highest-scoring window** |
| Baseline | `<pad>` embeddings (keeping `<s>`, `</s>`) |
| Steps | 32 (Captum `LayerIntegratedGradients` on the embedding layer) |
| Output | Per-token attribution (sum over embedding dims), normalized to [−1, 1]; aggregated per line (sum) |
| Budget | ≤ 8 s p95 for 512 tokens on 2 vCPU †; timeout ⇒ `ML_TIMEOUT` for that request only |
| Fallback | If memory is tight: leave-one-line-out occlusion on the ONNX model (slower but no PyTorch) |
| Sanity | Completeness check: Σ attributions ≈ f(x) − f(baseline) within 5%; logged |

---

## 9. Artefacts (in the model-set bundle)

```
codebert/1.0.0/
├── model.int8.onnx          # served
├── model.fp32.onnx          # kept for parity checks (not loaded at runtime)
├── tokenizer/               # tokenizer.json, vocab.json, merges.txt, special_tokens_map.json
├── pytorch/                 # model.safetensors + config.json (ml-explain only; safetensors, never pickle)
├── temperature.json
├── metrics.json             # valid/test metrics, parity, quantization delta, latency
└── card.md                  # model card (ML_MODEL_SPECIFICATION §12)
```

---

## 10. Acceptance Checklist

- [ ] Accuracy on Devign test (S-A, FP32) ≥ 59.08% (SM-08) or deviation explained
- [ ] ONNX parity ≤ 1e-3; INT8 F1 drop ≤ 2 points
- [ ] Temperature fitted; ECE before/after recorded
- [ ] p95 ≤ 250 ms/window on target host
- [ ] IG completeness within 5% on 20 samples
- [ ] Artefacts hashed into the manifest ([MODEL_REGISTRY](MODEL_REGISTRY.md)); model card written

---

## 11. Commands

| Step | Command (from `ml-research`) |
|---|---|
| Fine-tune (notebook) | Open `notebooks/codebert_finetune.ipynb` → set `SETUP=S-A`, `DATA_VERSION`, run all (resumes automatically) |
| Fine-tune (script, GPU machine) | `uv run python train/codebert.py --setup S-A --lr 2e-5 --epochs 5 --out runs/codebert-sa` |
| Export ONNX + parity | `uv run python export/onnx_export.py --ckpt runs/codebert-sa/best --out build/codebert` && `uv run python export/parity.py --dir build/codebert` |
| Quantize | `uv run python export/quantize.py --dir build/codebert` |
| Calibrate | `uv run python calibrate/fit.py --model codebert --dir build/codebert --split valid` |
| Latency check | `cd ../apps/ml && uv run python bench/bench_inference.py --model-dir ../../ml-research/build/bundle --only codebert` |
