# Feature Engineering: FEATURE_SPEC v1

| Field | Value |
|---|---|
| Document ID | ML-09 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | `apps/ml/app/pipeline/features.py`, `apps/ml/app/pipeline/features/` (extractors), `models/features/v1.json`, `models/features/api_lists.v1.json` |
| Related | [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) · [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) · [DATA_PREPROCESSING](DATA_PREPROCESSING.md) · [INFERENCE_PIPELINE §4](INFERENCE_PIPELINE.md) · FR-ML-03 |

This document is the **single source** of the tree models' input features. CodeBERT does not use these features (it reads tokens, [CODEBERT_SPECIFICATION](CODEBERT_SPECIFICATION.md)).

---

## 1. Design Goals

| ID | Goal |
|---|---|
| FE-1 | **Same code, same vector**: deterministic extraction shared by training and serving (AR-1 in [ML_ARCHITECTURE](ML_ARCHITECTURE.md)) |
| FE-2 | **Explainable**: every feature has a plain-English meaning that SHAP output can show users (FR-RES-05) |
| FE-3 | **Multi-language**: one vector shape for C, C++, Python, JavaScript; language-specific features are 0 where they don't apply |
| FE-4 | **Cheap**: p95 ≤ 20 ms per typical unit; computed from the tree-sitter tree already built for segmentation |
| FE-5 | **No leakage**: no feature uses labels, file paths, project names, commit metadata or dataset IDs |

---

## 2. Feature Catalogue (FEATURE_SPEC v1)

49 features, in this exact order. **The order is part of the contract**: `models/features/v1.json` stores `[{index, name, group, dtype, extractor, languages}]` and tree models are trained against it. Any change (add, remove, reorder, change a definition) creates **v2** and requires retraining both tree models ([MODEL_VERSIONING §3](MODEL_VERSIONING.md)).

| # | Group | Feature | Definition | Languages |
|---|---|---|---|---|
| 1 | Size | `loc` | Physical lines of the unit | all |
| 2 | Size | `sloc` | Non-blank, non-comment lines | all |
| 3 | Size | `comment_ratio` | Comment lines ÷ `loc` | all |
| 4 | Size | `n_params` | Formal parameters | all |
| 5 | Size | `n_statements` | Statement nodes | all |
| 6 | Size | `n_tokens` | Lexical tokens (tree-sitter leaves) | all |
| 7 | Complexity | `cyclomatic` | McCabe complexity (lizard) | all |
| 8 | Complexity | `max_nesting` | Deepest nesting of blocks | all |
| 9 | Complexity | `n_branches` | `if`/`else if`/ternary/`case` nodes | all |
| 10 | Complexity | `n_loops` | `for`/`while`/`do` nodes | all |
| 11 | Complexity | `halstead_volume` | N × log2(n) over operators/operands | all |
| 12 | Complexity | `halstead_difficulty` | (n1/2) × (N2/n2) | all |
| 13 | Complexity | `halstead_effort` | difficulty × volume | all |
| 14 | Complexity | `n_returns` | Return statements | all |
| 15 | Control flow | `n_goto` | `goto` statements | C/C++ |
| 16 | Control flow | `n_early_returns` | Returns not at the end of the body | all |
| 17 | Control flow | `n_unchecked_calls` | Calls to must-check APIs (`malloc`, `read`, `fopen`, `snprintf`, …) whose result is not used in a condition | C/C++ |
| 18 | Control flow | `switch_no_default` | Switches without `default` | C/C++/JS |
| 19 | Control flow | `is_recursive` | 1 if the unit calls itself | all |
| 20 | Memory | `n_ptr_arith` | Pointer arithmetic expressions | C/C++ |
| 21 | Memory | `n_array_index` | Subscript expressions | all |
| 22 | Memory | `n_index_unchecked` | Subscripts whose index variable is not compared in an enclosing condition (heuristic) | C/C++ |
| 23 | Memory | `n_alloc` | `malloc`/`calloc`/`realloc`/`new` | C/C++ |
| 24 | Memory | `n_free` | `free`/`delete` | C/C++ |
| 25 | Memory | `alloc_free_delta` | `n_alloc − n_free` | C/C++ |
| 26 | Memory | `n_sizeof_ptr` | `sizeof` applied to a pointer variable (heuristic) | C/C++ |
| 27 | Memory | `n_casts` | Explicit casts | C/C++ |
| 28 | Risky API | `api_copy` | `strcpy`, `strcat`, `sprintf`, `gets`, `memcpy`, `memmove` | C/C++ |
| 29 | Risky API | `api_format` | `printf`-family calls with a non-literal format string | C/C++ |
| 30 | Risky API | `api_exec` | `system`, `popen`, `exec*`; Python `os.system`, `subprocess` with `shell=True`, `eval`, `exec`; JS `eval`, `Function`, `child_process.exec` | all |
| 31 | Risky API | `api_deserialize` | `pickle.loads`, `yaml.load` without safe loader, `marshal.loads`; JS `node-serialize` patterns | Py/JS |
| 32 | Risky API | `api_sql_concat` | String concatenation or f-string flowing into `execute`/`query` calls | Py/JS |
| 33 | Risky API | `api_file` | File opens with non-literal paths | all |
| 34 | Risky API | `api_random` | Non-cryptographic random APIs (`rand`, `random`, `Math.random`) | all |
| 35 | Risky API | `api_html_sink` | `innerHTML`, `document.write`, `dangerouslySetInnerHTML` | JS |
| 36 | Lexical | `n_unique_ids` | Distinct identifiers | all |
| 37 | Lexical | `avg_id_len` | Mean identifier length | all |
| 38 | Lexical | `literal_ratio` | Literal tokens ÷ tokens | all |
| 39 | Lexical | `n_string_literals` | String literals | all |
| 40 | Lexical | `n_numeric_literals` | Numeric literals | all |
| 41 | Lexical | `n_magic_numbers` | Numeric literals other than −1, 0, 1, 2 | all |
| 42 | Rule signal | `rule_low` | Fast-rule hits with severity low | all |
| 43 | Rule signal | `rule_medium` | … medium | all |
| 44 | Rule signal | `rule_high` | … high | all |
| 45 | Rule signal | `rule_critical` | … critical | all |
| 46 | Language | `lang_c` | One-hot | — |
| 47 | Language | `lang_cpp` | One-hot | — |
| 48 | Language | `lang_python` | One-hot | — |
| 49 | Language | `lang_javascript` | One-hot | — |

All features are `float32`. Missing or not applicable ⇒ `0`. No scaling or normalization (trees are scale-invariant). Rule-signal features (42–45) use **only the fast rule pack** that runs in every request, never Semgrep/Bandit, so training and serving see the same signal; they count security and bug rules only, not `quality` rules ([CODE_QUALITY_METRICS §4](../analysis/CODE_QUALITY_METRICS.md)).

---

## 3. Extraction Algorithms

All extractors receive a `UnitContext` (tree-sitter node of the unit, its source bytes, language, tokens list, fast-rule hits for the unit) and return a dict of their features.

| Group | Extractor | Method |
|---|---|---|
| Size (1–6) | `size.py` | `loc` from line span; `sloc` excludes blank and comment-only lines (comment nodes from the tree); `n_params` from the parameter list node; `n_statements` counts nodes of the language's statement types; `n_tokens` = leaf nodes excluding comments |
| Complexity (7–14) | `complexity.py` | `cyclomatic` and `max_nesting` from **lizard** on the unit source (same language mapping); Halstead from tree-sitter leaves classified as operators (operator/keyword node types per language table) and operands (identifiers, literals): `N = N1+N2`, `n = n1+n2`, volume `N·log2(n)` (0 if n ≤ 1), difficulty `(n1/2)·(N2/n2)` (0 if n2 = 0), effort = difficulty × volume |
| Control flow (15–19) | `control.py` | Node-type counts (`goto_statement`, `switch` without `default` case); early return = return whose nearest enclosing block isn't the function body's last statement; `is_recursive` = call whose callee identifier equals the unit name; `n_unchecked_calls` = calls to names in `api_lists.must_check` whose call expression is an expression statement (result discarded) or assigned to a variable never read in a condition within the unit |
| Memory (20–27) | `memory.py` (C/C++ only) | Pointer arithmetic = binary `+`/`-` or `++`/`--` where an operand is declared as pointer in the unit or parameters, or is a subscript base; `n_index_unchecked` = subscript whose index identifier does not appear in any enclosing `if`/`while`/`for` condition; allocation/free/cast counts by node type and callee name; `n_sizeof_ptr` = `sizeof(x)` where `x` is declared as a pointer |
| Risky API (28–35) | `risky_api.py` | Callee name (last identifier of the call target, plus `obj.method` for Python/JS) matched against `api_lists.v1.json` categories; argument checks: format-string calls count only when the format argument is not a string literal; `api_sql_concat` requires a binary `+`, template literal, f-string or `%`/`.format` expression flowing directly into an `execute`/`query` argument; `api_file` requires a non-literal path argument; `api_deserialize` excludes `yaml.load(…, Loader=SafeLoader)` |
| Lexical (36–41) | `lexical.py` | From the unit's leaves: distinct identifier names, mean identifier length, literal ratio, string/numeric literal counts; magic numbers = numeric literals not in {−1, 0, 1, 2} |
| Rule signal (42–45) | `rule_signal.py` | Count fast-rule hits whose range lies inside the unit, by severity |
| Language (46–49) | `language.py` | One-hot of the detected language |

### 3.1 API lists (`api_lists.v1.json`)

```json
{
  "version": "v1",
  "must_check": ["malloc", "calloc", "realloc", "read", "write", "fopen", "fread", "fwrite", "snprintf", "recv", "send"],
  "copy": ["strcpy", "strcat", "sprintf", "vsprintf", "gets", "memcpy", "memmove", "wcscpy", "wcscat"],
  "format": ["printf", "fprintf", "sprintf", "snprintf", "syslog", "vprintf", "vfprintf"],
  "exec": { "c": ["system", "popen", "execl", "execlp", "execv", "execvp"],
            "python": ["os.system", "os.popen", "subprocess.call", "subprocess.run", "subprocess.Popen", "eval", "exec"],
            "javascript": ["eval", "Function", "child_process.exec", "child_process.execSync", "setTimeout(string)"] },
  "deserialize": { "python": ["pickle.loads", "pickle.load", "marshal.loads", "yaml.load", "shelve.open"],
                   "javascript": ["unserialize", "deserialize"] },
  "sql_sinks": ["execute", "executemany", "query", "raw"],
  "random": ["rand", "srand", "random.random", "random.randint", "Math.random"],
  "html_sinks": ["innerHTML", "outerHTML", "document.write", "dangerouslySetInnerHTML", "insertAdjacentHTML"]
}
```

`subprocess.*` counts toward `api_exec` only when called with `shell=True`. The list is versioned with the feature spec; editing it changes feature values and therefore requires **v2**.

---

## 4. Implementation Contract

```python
# app/pipeline/features.py (sketch)
FEATURE_SPEC = load_spec("features/v1.json")            # names + order; validated against EXTRACTORS at import
EXTRACTORS: list[Extractor] = [size, complexity, control, memory, risky_api, lexical, rule_signal, language]

def extract(units: list[UnitContext]) -> np.ndarray:    # shape (n_units, 49), dtype float32
    rows = np.zeros((len(units), len(FEATURE_SPEC)), dtype=np.float32)
    for i, u in enumerate(units):
        values: dict[str, float] = {}
        for ex in EXTRACTORS:
            if u.language in ex.languages:
                values.update(ex(u))
        for j, f in enumerate(FEATURE_SPEC):
            rows[i, j] = values.get(f.name, 0.0)
    if not np.isfinite(rows).all():
        raise FeatureError("non-finite feature")          # → 500 INTERNAL, logged with unit hash only
    return rows

def digest(row: np.ndarray) -> str:                      # features_digest in responses (reuse for SHAP)
    return hashlib.sha256(row.tobytes()).hexdigest()[:16]
```

| Rule | Detail |
|---|---|
| FI-1 | Startup fails if `features/v1.json` names don't match what the extractors produce (no silent zero columns) |
| FI-2 | Extractors MUST be pure functions of `UnitContext`; no global state, no I/O, no randomness |
| FI-3 | Per-unit extraction time is measured; units over 200 ms are logged (hash + language only) |
| FI-4 | Training (`ml-research/data/prepare.py`) calls the same `extract()` and stores the matrix with the spec version |

---

## 5. Feature Quality Checks

| Check | When | Action on failure |
|---|---|---|
| Determinism: re-extract 500 units, identical bytes | Every data pipeline run and CI | Fail |
| No NaN/inf | Every extraction | Fail (500) |
| Constant features on training set | Data report | Warn; review for bugs (e.g. language-specific feature always 0 on C/C++ data is expected for `api_html_sink`) |
| Distribution drift: train vs Python/JS sanity sets | Data report | Report (explains OOD behaviour) |
| Correlation > 0.95 pairs | Data report | Report only (trees tolerate it; noted for SHAP interpretation) |
| Leakage audit (E-09 ablation without rule signals) | Model evaluation | Report ([MODEL_EVALUATION §4](MODEL_EVALUATION.md)) |

---

## 6. Feature Names for Users (SHAP display)

`models/features/v1.json` also holds a short display label per feature, used in SHAP charts and explanations:

| Feature | Display label |
|---|---|
| `api_copy` | Unbounded copy calls (strcpy, memcpy…) |
| `n_index_unchecked` | Array indexes without a bounds check |
| `max_nesting` | Deepest nesting level |
| `api_exec` | Command / code execution calls |
| `rule_high` | High-severity rule matches |
| … | One label per feature, ≤ 40 characters |

---

## 7. Changing Features (v2 process)

1. Propose the change in a PR to this document (new rows, changed definitions) with the reason and expected benefit.
2. Implement extractors behind `FEATURE_SPEC_VERSION=v2`; keep v1 working.
3. Re-run data preparation, retrain both tree models, re-fit calibrators and ensemble weights ([MODEL_TRAINING](MODEL_TRAINING.md)).
4. Compare v1 vs v2 on validation; adopt only if tree-model F1 improves or explainability improves at equal F1.
5. Release a new model set (major version bump for both tree models, [MODEL_VERSIONING §3](MODEL_VERSIONING.md)).

---

## 8. Tests and Commands

| Test | Command |
|---|---|
| Unit tests per extractor with hand-computed values (one fixture per language) | `cd apps/ml && uv run pytest tests/unit/features` |
| Spec/extractor consistency (FI-1) | `uv run pytest tests/unit/features/test_spec.py` |
| Determinism and timing on the golden set | `uv run pytest tests/golden -k features` |
| Print the vector for a file (debugging) | `uv run python -m app.pipeline.features --file sample.c --language c` |
