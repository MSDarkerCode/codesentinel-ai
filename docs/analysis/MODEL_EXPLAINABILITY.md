# Model Explainability

| Field | Value |
|---|---|
| Document ID | CA-11 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (methods) · DA-FE (presentation) · DA-AI (AI explanations) |
| Date | 2026-12-16 |
| Related | [ADR-0017](../architecture/ADR/0017-codebert-attribution.md) · [CODEBERT_SPECIFICATION §8](../ml/CODEBERT_SPECIFICATION.md) · [XGBOOST_SPECIFICATION §5](../ml/XGBOOST_SPECIFICATION.md) · [AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md) · [HALLUCINATION_CONTROL](../ai/HALLUCINATION_CONTROL.md) · FR-RES-03, FR-RES-05, FR-RES-06, FR-MOD-01 – FR-MOD-04 · NFR-USE-02 |

---

## 1. Explanation Layers

Users can always answer "why was this flagged?" at the depth they want.

| Layer | Question answered | Method | Cost | Release |
|---|---|---|---|---|
| E1 Rule explanation | What pattern, why it's dangerous, how to fix | Rule message + remediation + rule doc + CWE link | Free (stored) | R1 |
| E2 Model summary | Which models flagged it and how strongly | Calibrated probabilities, agreement, ensemble weights | Free (stored) | R1 |
| E3 Top factors | Which code properties pushed the tree models up | XGBoost `pred_contribs` top 3 (in every analysis) | ~ms | R1 |
| E4 Feature attribution | Full SHAP breakdown for XGBoost and GB | SHAP TreeExplainer, top-k with base value | ≤ 300 ms | R2 |
| E5 Token heatmap | Which tokens/lines drove CodeBERT | Integrated Gradients on the top window | ≤ 8 s | R2 |
| E6 AI explanation | Plain-language explanation grounded in E1–E5 and the knowledge base | LLM with citations and guardrails | Seconds; budgeted | R2 (OQ-24) |

---

## 2. Methods

### 2.1 Tree models (E3, E4)

| Item | Detail |
|---|---|
| Method | Exact tree SHAP (TreeExplainer, path-dependent); XGBoost native `pred_contribs` for E3 |
| Units | Log-odds contributions; the UI shows direction and relative size, not raw log-odds |
| Labels | Feature display labels from `features/v1.json` ([FEATURE_ENGINEERING §6](../ml/FEATURE_ENGINEERING.md)) |
| Faithfulness | Additivity check: Σ contributions + base = margin within 1e-3 (AC-F13-1) |

### 2.2 CodeBERT (E5)

| Item | Detail |
|---|---|
| Method | Integrated Gradients (Captum), 32 steps, `<pad>` baseline, on the highest-scoring window, FP32 PyTorch in `ml-explain` |
| Output | Token attributions → line attributions (sum), normalized to [−1, 1] |
| Faithfulness | Completeness: Σ attributions ≈ f(x) − f(baseline) within 5%, logged |
| Fallback | Line occlusion on ONNX if `ml-explain` is unavailable; or "heatmap unavailable" |

### 2.3 Ensemble (E2)

Shows each model's calibrated probability, the weights used, the formula with numbers ("0.5 × 0.88 + 0.3 × 0.79 + 0.2 × 0.74 = 0.83"), the threshold for the active policy and agreement.

### 2.4 AI explanation (E6)

Generated only from evidence the platform already has (rule docs, SHAP factors, heatmap lines, KB chunks), with citations; labelled AI-generated; never changes the verdict; deterministic explanation if AI is unavailable ([AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md), [HALLUCINATION_CONTROL](../ai/HALLUCINATION_CONTROL.md)).

---

## 3. Presentation

| Where | Shows |
|---|---|
| Issue drawer | E1 (what/why/fix, CWE), E2 (model scores, agreement), E3 (top factors), expandable E4/E5, E6 section |
| Models tab | E2 for every unit; agreement matrix; disagreement filter |
| Explain tab | E4 charts for both tree models, E5 heatmap on the code viewer, plain summary sentence |
| Accessibility | Charts have a text summary and table view; heatmap intensity also available as a sorted line list (no colour-only meaning) |

Example plain summary (generated deterministically from E3/E4): "Flagged mainly because of 3 unbounded copy calls and an array index without a bounds check; nesting depth 5 also contributed."

---

## 4. Honesty Rules

| ID | Rule |
|---|---|
| EX-1 | Attributions explain the **model**, not the ground truth: the UI says "what influenced the model" |
| EX-2 | Never show an explanation that failed its faithfulness check; show "explanation unavailable" instead |
| EX-3 | Explanations are computed against the exact model set that produced the scan; if the deployed set differs, the explanation states the version used |
| EX-4 | No explanation without code: if code is no longer available (24 h, no opt-in), explanations return `EXPLAIN_UNAVAILABLE` |
| EX-5 | AI text is always labelled and cited; E1–E5 remain visible next to it |

---

## 5. Evaluation

| Check | Target |
|---|---|
| SHAP additivity, IG completeness | 100% of sampled explanations pass |
| Usability: testers find why a finding was raised | 4 of 5 (NFR-USE-02) |
| Explanation helpfulness (survey) | ≥ 4.0 / 5 (SM-21) |
| AI faithfulness and citation precision | ≥ 0.90 (NFR-AI-04, EV-EXPLAIN) |

Commands: `cd apps/ml && uv run pytest tests/unit/explain` · `pnpm --filter gateway test:int -- explain`.
