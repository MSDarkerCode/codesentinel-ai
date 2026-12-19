# Dataset Specification: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ML-02 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-ML |
| Date | 2026-12-16 |
| Related | [ML_ARCHITECTURE](ML_ARCHITECTURE.md) · [DATA_PREPROCESSING](DATA_PREPROCESSING.md) (code-level preprocessing) · [ML_MODEL_SPECIFICATION](ML_MODEL_SPECIFICATION.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) · [ADR-0011](../architecture/ADR/0011-datasets-and-splits.md) · [INTEGRATIONS §8](../architecture/INTEGRATIONS.md) · [ASSUMPTIONS A-07, A-12](../requirements/ASSUMPTIONS.md) |
| Tasks | T-MLD-001 (acquisition), T-MLD-002 (dedup + split), T-MLD-003 (features), T-HUM-004 (licence approval) |

Facts about public datasets below come from their papers and dataset cards; row counts in *our* processed data are filled only after the pipeline runs (data report, §9).

---

## 1. Dataset Inventory

| ID | Dataset | Role | Language | Used for |
|---|---|---|---|---|
| **DS-1** | **Devign** via CodeXGLUE Defect Detection | **Benchmark** (train / valid / test) | C | Training, calibration, thresholds, headline metrics |
| **DS-2** | **Big-Vul** (MSR 2020) | **Augmentation** (training only) | C/C++ | Setup "Devign + Big-Vul" |
| **DS-3** | Golden known-bad / known-good suite | Regression gate | C, C++, Python, JS | NFR-ML-06, AC-F03-7 |
| **DS-4** | Python and JavaScript sanity sets | Out-of-distribution check | Python, JS | Separate report (§3) |
| **DS-5** | Segmentation and detection golden fixtures | Pipeline correctness | C, C++, Python, JS | AC-F02-3, AC-F03-1 |
| **DS-6** | Rule fixtures (positive/negative per rule) | Rule correctness | all | AC-F03-2 |
| **DS-7** | Beta feedback export | Future retraining analysis only | all | Not used for training in this project (FR-MEM-05) |

---

## 2. Public Datasets

### 2.1 DS-1 Devign (CodeXGLUE Defect Detection)

| Property | Value |
|---|---|
| Origin | Zhou et al. (NeurIPS 2019); packaged by CodeXGLUE (Microsoft) |
| Content | 27,318 manually labelled C functions from two open-source projects, **QEMU** and **FFmpeg**, extracted from security-related commits |
| Official split | 80/10/10 random split by CodeXGLUE: **21,854 train / 2,732 valid / 2,732 test** |
| Fields | `id`, `func` (source), `target` (0/1), `project`, `commit_id` |
| Class balance | About 46% vulnerable / 54% non-vulnerable (to be confirmed per split in the data report) |
| Official metric | **Accuracy** (CodeXGLUE leaderboard); published CodeBERT baseline **62.08%** accuracy (A-07, SM-08) |
| Access | CodeXGLUE repository scripts or the Hugging Face mirror `google/code_x_glue_cc_defect_detection` (Parquet) |
| Licence | Dataset card tags it **C-UDA** (Computational Use of Data Agreement); some mirrors say "no known licence". **Verify and record** in the licence memo (T-RUL-001 → T-HUM-004) |
| Known issues | Random split ⇒ functions from the same commit can appear in train and test; only two projects; label noise from commit-based labelling |

### 2.2 DS-2 Big-Vul

| Property | Value |
|---|---|
| Origin | Fan, Li, Wang, Nguyen, *A C/C++ Code Vulnerability Dataset with Code Changes and CVE Summaries*, MSR 2020 |
| Content | 188,636 C/C++ functions from 348 GitHub projects (2002–2019); **10,900 vulnerable (≈ 5.7%)**; 3,754 CVEs across 91 CWE types; CSV with CVE and commit metadata; line-level labels for vulnerable functions |
| Labels | A function is vulnerable if lines in it were changed by a vulnerability-fixing commit; other functions in the project are non-vulnerable |
| Use here | **Training only**, after dedup against all Devign splits (ADR-0011); never in validation or test |
| Licence | **Verify** (repository licence and terms) before download; record in the licence memo; never redistribute raw data |
| Known issues | Strong class imbalance; label noise (unchanged functions in vulnerable files labelled 0; changed-but-not-vulnerable lines labelled 1); **overlap risk with Devign** because Big-Vul also covers projects such as FFmpeg and QEMU, so cross-dataset leakage must be removed (§5.4) |

---

## 3. Project-Created Datasets

All are **synthetic or hand-written by the team** (no real user code, no copied third-party code beyond short, licence-compatible snippets), stored in the repository under `apps/ml/tests/fixtures/` or `ml-research/data/project/`.

| ID | Size target | Construction | Labels |
|---|---|---|---|
| DS-3 known-bad | ≥ 60 units (C 25, C++ 15, Python 10, JS 10) | Classic weakness patterns: unchecked copies, format strings, use-after-free, command/SQL injection, unsafe deserialization | 1 (must be flagged under Recall) |
| DS-3 known-good | ≥ 60 units, paired with known-bad where possible (fixed versions) | Safe equivalents | 0 (≤ 10% flagged under Balanced †) |
| DS-4 Python sanity | ≥ 100 units, 50/50 | Hand-written vulnerable/safe pairs per CWE family | 0/1 |
| DS-4 JS sanity | ≥ 100 units, 50/50 | Same | 0/1 |
| DS-5 segmentation | ≥ 40 files | Edge cases: macros, nested functions, classes, decorators, arrow functions, syntax errors | Expected units + ranges |
| DS-5 language detection | ≥ 200 snippets (50/language) incl. ambiguous C vs C++ | Short and long snippets | Language label |
| DS-6 rule fixtures | ≥ 1 positive and 1 negative per rule | Per rule | Fires / does not fire |

DS-3 and DS-4 are frozen per model set (hash recorded in the manifest) so regression results are comparable.

---

## 4. Label Definitions

| Label | Meaning in this project | Caveat shown in model cards |
|---|---|---|
| **1 (positive)** | The dataset marks the function as vulnerable (Devign: manual label on security-related commit; Big-Vul: changed by a CVE-fixing commit) | Not proof of exploitability |
| **0 (negative)** | Not marked vulnerable | May still contain defects (unlabelled positives) |

No relabelling of public data. Suspected label errors found during error analysis are logged (`reports/label_issues.csv`) but not changed, so results stay comparable.

---

## 5. Preprocessing Pipeline

Implemented in `ml-research/data/prepare.py` using the shared pipeline modules from `apps/ml/app/pipeline/` (one implementation for training and serving).

```mermaid
flowchart LR
    A[Download<br/>+ sha256 verify] --> B[Unify schema]
    B --> C[Parse check<br/>+ clean]
    C --> D[Normalize<br/>+ hash]
    D --> E[Exact dedup]
    E --> F[Near-dup removal<br/>MinHash]
    F --> G[Cross-dataset<br/>leakage removal]
    G --> H[Assign splits]
    H --> I[Features +<br/>tokenization]
    I --> J[Data report<br/>+ manifest]
```

### 5.1 Download and verify

- Scripts `download_devign.py`, `download_bigvul.py` fetch fixed revisions and verify **sha256** checksums recorded in `ml-research/data/checksums.json`.
- Raw files go to `ml-research/data/raw/` (git-ignored; stored in the owner's private storage).

### 5.2 Unified schema

| Field | Type | Source |
|---|---|---|
| `uid` | string | `devign:{id}` or `bigvul:{row}` |
| `source` | enum `devign` \| `bigvul` | — |
| `project` | string | Devign `project`; Big-Vul project name |
| `commit_id` | string | Both |
| `cwe` | string \| null | Big-Vul only |
| `language` | `c` \| `cpp` | Devign: `c`; Big-Vul: from file extension |
| `code` | string | `func` / function body |
| `label` | int 0/1 | `target` / `vul` |
| `official_split` | `train` \| `valid` \| `test` \| null | Devign only |

### 5.3 Parse check and cleaning

| Step | Rule | Logged |
|---|---|---|
| Parse | tree-sitter parse; keep functions with ≤ 10% error nodes (Devign functions are kept even if partially unparseable, to preserve the official test split, and flagged) | Count per source |
| Empty / trivial | Drop functions with < 3 statements (Big-Vul only) | Count |
| Encoding | Decode as UTF-8 with replacement; drop if > 1% replacement characters (Big-Vul only) | Count |
| Very long | Keep; record token length distribution (affects the 512-token window) | Histogram |

**The Devign test and validation splits are never filtered**, so results remain comparable with published numbers.

**Rows the service cannot score (T-MLD-004).** Devign valid and test rows that the serving path refuses or never model-scores (`prepare()` errors such as SYNTAX, LINES, MINIFIED, and units that are too small) are excluded from the tree-model matrices and counted per split, source and reason in the data report. Their uids are kept under `processed/` (git-ignored). The official split itself stays intact, so T-MLD-006 can still report the comparable full-split number with a documented fallback.

### 5.4 Deduplication and leakage control

| Step | Method | Scope |
|---|---|---|
| Normalization | Strip comments, collapse whitespace, abstract identifiers/literals (`normalize.py`) | All |
| Exact duplicates | sha256 of normalized tokens; inside Devign train, keep one copy; for Big-Vul, drop any function whose hash matches **any** Devign function | All |
| Near duplicates | MinHash (128 permutations) on token 5-grams, LSH; Jaccard ≥ 0.9 ⇒ duplicate. Big-Vul functions near-duplicate to any Devign function are dropped | Big-Vul vs Devign; Big-Vul internal |
| Conflicting labels | Same normalized hash with different labels inside the training pool ⇒ drop all copies from training | Training pool |
| Devign train vs test | Report (not remove) exact/near duplicates between official train and test, so readers can judge leakage in the official split | Report only |

The assertion "no Big-Vul training function is an exact or near duplicate of a Devign validation/test function" fails the pipeline if violated (T-MLD-002 acceptance).

### 5.5 Splits

| Setup | Train | Validation | Test |
|---|---|---|---|
| **S-A Devign-only** (comparable) | Devign official train (after internal exact dedup) | Devign official valid | Devign official test |
| **S-B Devign + Big-Vul** (augmented) | S-A train + deduplicated Big-Vul (all) | Devign official valid | Devign official test |

Cross-validation for tree-model tuning uses **StratifiedGroupKFold (k=5) grouped by `commit_id`** inside the training set.

### 5.6 Class imbalance

S-A is near balanced. S-B is ~10–15% positive after merging (estimate; measured in the data report). Handling is part of model training ([ML_MODEL_SPECIFICATION §5](ML_MODEL_SPECIFICATION.md)): class weights, `scale_pos_weight`, or negative undersampling to 1:3 for CodeBERT. Validation and test keep their natural distribution.

### 5.6a As built (T-MLD-002)

`ml-research/data/prepare.py` implements §5.1–§5.5 and the data checks of §7 that need no features (MLT-20 to MLT-23). Where the build differs from the text above:

| Topic | As built |
|---|---|
| Output files | `processed/{setup}/{train,valid,test}.meta.parquet` (uid, source, project, commit_id, cwe, language, label, official_split, unit_hash, token_count, statements, flags). Features and tokens (§5.7) arrive with T-MLD-003 and T-MLD-005 |
| Unit | First non-module unit from `apps/ml/app/pipeline`. No function found (for example a macro-wrapped header) ⇒ whole text, flag `UNSEGMENTED`, same as DATA_PREPROCESSING §8. Text that cannot be parsed ⇒ hash of its whitespace-separated words, flag `UNPARSED:<reason>`. Devign rows are never dropped for either |
| Parse quality (Big-Vul only) | Dropped when the byte-coverage of ERROR/MISSING nodes exceeds 0.10 (the metric of DATA_PREPROCESSING §3), when it cannot be parsed or decoded, or when the unit has fewer than 3 statements |
| Near duplicates | MinHash, 128 permutations, token 5-grams, seed 42, derived with `hashlib` (never the built-in `hash()`). LSH banding (32 bands of 4) proposes candidates and the exact Jaccard similarity of the 5-gram sets (≥ 0.9) decides, so no false duplicates; banding can miss a pair |
| Leakage assertion (MLT-22) | Independent of LSH: exact hashes by set, near duplicates by an exhaustive scan of every Big-Vul training unit against Devign valid and test. Any hit fails the run |
| Devign train vs valid/test | **Owner decision (Q1, T-MLD-002):** reported, not removed. The report lists, per pair, the rows with an exact copy and the rows with a near copy |
| Big-Vul | Deferred (D-013, LIC-6). The S-B path is implemented and tested on synthetic data and stays refused until `sources.yaml` marks `bigvul` approved. The Big-Vul CSV column names in `_schema.py` come from the MSR 2020 release and are **not verified against the real file** |
| Public files | `manifests/data-YYYY.MM.n.json` and `reports/data-YYYY.MM.n.md` hold counts, rates, hashes, versions and timings only; the writers refuse code-like values. Raw, interim and processed data are git-ignored |

### 5.7 Features and tokenization

- Features: FEATURE_SPEC v1 → `processed/{setup}/{split}.features.parquet` (T-MLD-004, `ml-research/data/features.py`). Each row gets exactly the vector the service would compute for the unit it would score: `prepare(code, "c")` (the language hint), the fast rules, then the first non-module unit; the `<module>` unit when there is no function; otherwise the row is excluded (`NO_UNIT`). A first unit the service never model-scores is excluded (`TOO_SMALL`, `UNIT_CAP`), and so is a row `prepare()` refuses (`PARSE_ERROR:SYNTAX`, `PAYLOAD_TOO_LARGE:LINES`, `PARSE_ERROR:MINIFIED`). The same rule holds for train, valid and test. Counts per split, source and reason are in the data report (`rows_in = rows_out + excluded`); the excluded uids are in `{split}.excluded.parquet` (git-ignored). The stage stops training when more than 10% of a split is excluded.
- Exclusions are not random: on the S-A train split the excluded rows are 60.7% positive against 46.3% for all rows, so the kept train positive rate is 45.3% (data-2026.12.3).
- Tokens: CodeBERT tokenizer, `<s>` + first 510 tokens + `</s>` → `processed/{setup}/{train,valid}.tokens.arrow` (training; T-MLD-005, `ml-research/data/tokens.py`); windowing is applied only at inference and in the windowing ablation. The rows are the features stage's kept rows; a row whose model text is empty after cleaning is excluded and counted. The test split is never tokenized for training, and its tokens never leave the laptop.

---

## 6. Storage Layout and Versioning

```
ml-research/data/
├── checksums.json            # raw file hashes (committed)
├── raw/                      # git-ignored
├── interim/                  # unified + cleaned (git-ignored)
├── processed/{S-A,S-B}/      # features, tokens, split files (git-ignored)
├── project/                  # DS-3, DS-4 (committed; synthetic)
└── manifests/data-{version}.json   # committed: version, source revisions, counts, file hashes, pipeline commit
```

| Item | Rule |
|---|---|
| Data version | `data-YYYY.MM.n`, created by each successful pipeline run |
| Traceability | Every MLflow training run logs the data version and manifest hash (NFR-ML-05) |
| Redistribution | Raw and processed public data are **never committed or published**; only counts, hashes and the scripts |

---

## 7. Quality Checks (automated in `prepare.py`)

| Check | Fails the run if |
|---|---|
| Checksums | Any raw file hash differs |
| Devign split sizes | Not exactly 21,854 / 2,732 / 2,732 rows |
| Leakage | Any Big-Vul training unit duplicates a Devign valid/test unit (§5.4) |
| Label values | Any label not in {0, 1} |
| Feature determinism | Re-extracting a 500-unit sample gives different vectors |
| Feature sanity | Any feature NaN/inf; any feature constant across the whole training set (warning) |
| Class balance drift | Positive rate per split differs from the previous data version by > 2 points (warning) |

---

## 8. Ethics, Licensing and Privacy

Licence register and rules LIC-1 – LIC-7: [DATASET_LICENSES](DATASET_LICENSES.md).

| Topic | Rule |
|---|---|
| Licences | Each dataset's licence and terms are recorded in `THIRD_PARTY_NOTICES` and the licence memo; use is non-commercial and computational (A-12) |
| No user data | User code is never added to training data in this project. DS-7 export contains fingerprints, verdicts and scores, plus code only for scans whose owners opted in to "Save code with history" |
| Security content | Datasets contain real historical vulnerabilities in public projects; they are used to detect, not exploit. No exploit generation |
| Attribution | Papers cited in model cards and README |

---

## 9. Data Report (generated each run)

`reports/data-{version}.md` with:

| Section | Content |
|---|---|
| Counts | Rows per source and split before/after each pipeline step |
| Dedup | Exact/near duplicates removed; Devign train–test overlap (reported) |
| Balance | Positive rate per split and setup |
| Length | Token-length distribution; share of functions > 512 tokens |
| CWE | Top CWE types in Big-Vul training portion |
| Projects | Function counts per project (Devign: QEMU vs FFmpeg) |
| Checks | Results of §7 |

---

## 10. Data Card Template

```markdown
# Data card: data-{version}
- Sources and revisions: Devign (CodeXGLUE) @ {rev}; Big-Vul @ {rev}
- Setups: S-A Devign-only; S-B Devign+Big-Vul
- Counts after processing: train {n} ({pos}%), valid 2,732, test 2,732
- Dedup/leakage: {summary}
- Licences: {summary + memo link}
- Known limitations: two-project benchmark, label noise, C/C++ only
- Pipeline commit: {sha}; manifest hash: {hash}
```
