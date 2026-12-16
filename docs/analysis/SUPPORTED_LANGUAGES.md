# Supported Languages

| Field | Value |
|---|---|
| Document ID | CA-02 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Related | [ADR-0025](../architecture/ADR/0025-language-support.md) · [DATA_PREPROCESSING §3–§5](../ml/DATA_PREPROCESSING.md) · [ML_MODEL_SPECIFICATION §9](../ml/ML_MODEL_SPECIFICATION.md) · NFR-ML-08 · OQ-29 |

---

## 1. Support Matrix

| Language | Extensions | Parser | Fast rules | ML models | Release | UI note |
|---|---|---|---|---|---|---|
| **C** | `.c`, `.h` | tree-sitter-c | `c-core` pack | **Trained** (Devign, Big-Vul) | R1 | — |
| **C++** | `.cc`, `.cpp`, `.cxx`, `.hpp`, `.hh`, `.h` (if C++ syntax) | tree-sitter-cpp | `c-core` + `cpp-core` | **Trained** (Big-Vul C++ portion; Devign is C) | R1 | — |
| **Python** | `.py` | tree-sitter-python | `py-core` | Experimental (out of distribution) | R1 | "ML is experimental for Python; rules are the primary signal" |
| **JavaScript** | `.js`, `.mjs`, `.cjs` | tree-sitter-javascript | `js-core` | Experimental | R1 | Same note |
| **TypeScript** | `.ts`, `.tsx` | tree-sitter-typescript | `js-core` adapted + `ts-core` | Experimental | **R2 (planned)** | Same note |
| Java | `.java` | tree-sitter-java | — | — | Later, if time allows | — |

Everything else returns `UNSUPPORTED_LANGUAGE` with the supported list (snippets) or is listed in `skippedFiles` (uploads/repos).

---

## 2. What "Experimental" Means

| Aspect | Trained languages (C/C++) | Experimental (Python, JS, TS) |
|---|---|---|
| Model scores shown | Yes | Yes, with the experimental label |
| Model findings raised | At the user's active policy | Only at the Precision threshold (proposed, OQ-29) |
| Evaluation | Devign test split ([MODEL_EVALUATION](../ml/MODEL_EVALUATION.md)) | DS-4 sanity sets, reported separately |
| Rule coverage | `c-core`, `cpp-core` | `py-core`, `js-core` |
| Risk score | Rules + models | Rules + models (model part conservative because of the Precision-only findings) |

The label is removed only when a labelled dataset for that language is added and evaluated.

---

## 3. Language Detection

Extension first, then grammar-fit scoring with C/C++ tie-break; ambiguous results return `LANGUAGE_AMBIGUOUS` with candidates ([DATA_PREPROCESSING §3](../ml/DATA_PREPROCESSING.md)). The user can always override the language in the editor.

---

## 4. Language-Specific Notes

| Language | Notes |
|---|---|
| C | Preprocessor not expanded; macros treated as calls; K&R function definitions parse |
| C++ | Templates and lambdas assigned to names are units; heavy macro code may produce error nodes (unit still scored if ≤ 30% errors) |
| Python | Nested functions are separate units; decorators included in the unit range; docstrings removed from model input |
| JavaScript | Arrow functions are units only when named (assigned); JSX not supported in `.js` (use `.jsx` with TypeScript support in R2) |

---

## 5. Adding a Language (checklist)

- [ ] ADR or ADR amendment (ADR-0025)
- [ ] Grammar pinned; detection rules and extension map updated ([DATA_PREPROCESSING §3](../ml/DATA_PREPROCESSING.md))
- [ ] Segmentation rules and golden fixtures (DS-5)
- [ ] Feature extractors mapped (language-specific features default 0) → may require FEATURE_SPEC v2 ([FEATURE_ENGINEERING §7](../ml/FEATURE_ENGINEERING.md))
- [ ] Core rule pack with fixtures ([STATIC_ANALYSIS_DESIGN](STATIC_ANALYSIS_DESIGN.md))
- [ ] Sanity set (≥ 100 units) and experimental label
- [ ] Contracts: `Language` enum in `gateway.yaml` and `ml.yaml`; Web language list from `/config`
- [ ] New model set if features or rule packs change ([MODEL_VERSIONING §2](../ml/MODEL_VERSIONING.md))
