# Code Analysis Specification: What the Platform Analyzes

| Field | Value |
|---|---|
| Document ID | CA-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (scope) · DA-ML (detection) |
| Date | 2026-12-16 |
| Related | [PRD §5](../requirements/PRD.md) (F-02, F-03) · [ML_MODEL_SPECIFICATION](../ml/ML_MODEL_SPECIFICATION.md) · [ADR-0012](../architecture/ADR/0012-static-analysis-engine.md) · [ADR-0025](../architecture/ADR/0025-language-support.md) |

**Code-analysis documents**

| Topic | Document |
|---|---|
| Scope and vocabulary | **CODE_ANALYSIS_SPECIFICATION** (this) |
| Inputs | [SUPPORTED_LANGUAGES](SUPPORTED_LANGUAGES.md) · [CODE_INPUT_VALIDATION](CODE_INPUT_VALIDATION.md) · parsing: [DATA_PREPROCESSING](../ml/DATA_PREPROCESSING.md) |
| Detection | [STATIC_ANALYSIS_DESIGN](STATIC_ANALYSIS_DESIGN.md) · [VULNERABILITY_DETECTION](VULNERABILITY_DETECTION.md) · [BUG_DETECTION](BUG_DETECTION.md) · [CODE_QUALITY_METRICS](CODE_QUALITY_METRICS.md) |
| Outputs | [MODEL_OUTPUT_SCHEMA](MODEL_OUTPUT_SCHEMA.md) · [CONFIDENCE_SCORING](CONFIDENCE_SCORING.md) · [MODEL_EXPLAINABILITY](MODEL_EXPLAINABILITY.md) · [FALSE_POSITIVE_HANDLING](FALSE_POSITIVE_HANDLING.md) |
| Flow | [ANALYSIS_PIPELINE](ANALYSIS_PIPELINE.md) |

---

## 1. Purpose

CodeSentinel AI finds **functions that are likely to contain security vulnerabilities or bugs**, points to the exact lines where known-dangerous patterns occur, explains why, and tracks the user's recurring weaknesses. It is a review aid: it ranks and explains risk; it does not prove code safe or unsafe.

---

## 2. What Is Analyzed

| Aspect | Scope |
|---|---|
| Languages | C, C++, Python, JavaScript (TypeScript planned for R2) ([SUPPORTED_LANGUAGES](SUPPORTED_LANGUAGES.md)) |
| Inputs | Pasted snippet; uploaded files or ZIP (R2); GitHub repository at a ref (R2); pull-request diff (R2) ([CODE_INPUT_VALIDATION](CODE_INPUT_VALIDATION.md)) |
| Unit of analysis | **Function / method** (plus one `<module>` unit for top-level code) ([DATA_PREPROCESSING §5](../ml/DATA_PREPROCESSING.md)) |
| Scope of reasoning | **Intra-procedural**: each unit is judged on its own text; rules look at syntax patterns inside one file; no cross-file data flow |
| Code treatment | Parsed, never compiled or executed (NFR-SEC-06) |

---

## 3. What Is Detected

| Kind | Meaning | Primary detectors | Counts toward risk score? |
|---|---|---|---|
| **Security** (`security`) | Weaknesses that may be exploitable (CWE-mapped) | Fast rules, deep rules (async), ML ensemble | Yes |
| **Bug** (`bug`) | Defects that cause wrong behaviour or crashes but aren't primarily security issues | Fast rules; ML ensemble signal (`defect-risk`) | Yes |
| **Quality** (`quality`) | Maintainability problems (complexity, size, nesting) | Metric-threshold rules | **No** (shown separately, [CODE_QUALITY_METRICS](CODE_QUALITY_METRICS.md)) |

### 3.1 Category taxonomy (`finding.category`)

| Category | Kind | Examples | Typical CWE |
|---|---|---|---|
| `memory-safety` | security | Unbounded copy, out-of-bounds index, use-after-free, double free, `sizeof` on pointer | 119, 120, 125, 787, 415, 416, 467 |
| `injection` | security | OS command, SQL, code `eval`, format string, HTML sink (XSS) | 78, 89, 94/95, 134, 79 |
| `path-traversal` | security | File path from untrusted input | 22 |
| `insecure-deserialization` | security | `pickle.loads`, unsafe `yaml.load` | 502 |
| `crypto-misuse` | security | Weak hash for passwords, insecure randomness for secrets, hard-coded keys | 327, 328, 330, 338, 798 |
| `information-exposure` | security | Hard-coded credentials, secrets in logs | 798, 532 |
| `resource-management` | bug | Leaked file/socket/memory, unchecked allocation | 401, 404, 690 |
| `error-handling` | bug | Ignored return values, empty `catch`/`except`, broad exception swallowing | 252, 390, 396 |
| `correctness` | bug | Assignment in condition, unreachable code, mutable default argument, loose equality with `null`, integer overflow patterns | 480, 561, 190 |
| `concurrency` | bug | Check-then-use on files (TOCTOU) | 367 |
| `maintainability` | quality | High complexity, deep nesting, very long function, many parameters | — |
| `defect-risk` | security/bug | ML ensemble finding without a more specific category | — |

The enum is defined once in `packages/contracts/ml/analysis-result.schema.json` ([MODEL_OUTPUT_SCHEMA §4](MODEL_OUTPUT_SCHEMA.md)); adding a category is a contract change.

### 3.2 Severity scale

| Severity | Definition | Examples |
|---|---|---|
| `critical` | Direct path to code execution or memory corruption with a classic, well-known pattern | `gets()`, `system()` with concatenated input, `eval` of request data |
| `high` | Likely exploitable or crash-causing under common conditions | `strcpy` into a fixed buffer, SQL built by concatenation, `pickle.loads` on external data |
| `medium` | Risky pattern that needs specific conditions or context | Unchecked `malloc`, format string from a variable, weak hash |
| `low` | Defensive issue or minor bug pattern; quality findings | Empty `except`, magic numbers, high complexity |

Model findings use severity from the policy band their probability falls in ([CONFIDENCE_SCORING §4](CONFIDENCE_SCORING.md)).

---

## 4. Detection Sources

| Source | `finding.source` | Runs | Strength | Weakness |
|---|---|---|---|---|
| Fast rules (own tree-sitter rules) | `rule` | Every request | Exact lines, CWE, clear fix | Only known patterns; syntax-level |
| Deep rules (Semgrep, Bandit) | `rule` (`engine: semgrep\|bandit`) | Async uploads/repos (`engine: full`), after licence approval | Broader rule sets | Slower; async only |
| ML ensemble (CodeBERT + XGBoost + GB) | `ensemble` | Every request | Learns patterns beyond rules; ranks functions | Function-level only; trained on C/C++; probabilistic |

---

## 5. Outputs (summary)

Per analysis: language, units with three model scores + ensemble + agreement + risk, findings (rule and ensemble) with severity, confidence, CWE, message, remediation, fingerprint, and a scan-level risk score with severity counts. Schema: [MODEL_OUTPUT_SCHEMA](MODEL_OUTPUT_SCHEMA.md).

---

## 6. Explicit Non-Goals and Limitations

| Not done | Why / alternative |
|---|---|
| Executing, compiling, fuzzing or symbolically executing code | Safety and scope (NFR-SEC-06) |
| Inter-procedural or cross-file taint tracking | Out of scope for this project; rules are syntax-level; models are function-level |
| Dependency vulnerability scanning (SCA), container scanning | Different product category (OOS) |
| Full secrets scanning of repositories | Only simple hard-coded credential patterns |
| Guarantee of completeness | A clean result means "no known pattern found and low model risk", not "secure" |
| Languages beyond the supported list | `UNSUPPORTED_LANGUAGE` |

These limitations are stated in the UI (results footer and model cards).

---

## 7. Quality Targets

| Target | Source |
|---|---|
| Every fast rule has positive and negative fixtures; ≥ 90% precision on its fixtures and the known-good suite | [STATIC_ANALYSIS_DESIGN §6](STATIC_ANALYSIS_DESIGN.md) |
| Ensemble F1 ≥ best single model; ECE ≤ 0.10 | NFR-ML-02, NFR-ML-03 |
| 100% of DS-3 known-bad flagged under Recall | NFR-ML-06 |
| Perceived false-positive share ≤ 35% in beta | SM-22 |
