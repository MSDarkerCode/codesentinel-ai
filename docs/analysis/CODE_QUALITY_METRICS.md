# Code Quality Metrics

| Field | Value |
|---|---|
| Document ID | CA-07 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (computation) · DA-FE (display) |
| Date | 2026-12-16 |
| Related | [FEATURE_ENGINEERING](../ml/FEATURE_ENGINEERING.md) · [STATIC_ANALYSIS_DESIGN §5](STATIC_ANALYSIS_DESIGN.md) · [UI_UX_SPECIFICATION §4.3](../frontend/UI_UX_SPECIFICATION.md) |

---

## 1. Purpose and Position

Quality metrics describe **how hard a function is to understand and change**. They help explain model behaviour (complex code is riskier) and give users maintainability hints. They are **not** security findings: quality findings never change the risk score.

---

## 2. Metrics per Unit

All metrics come from the same extractors as FEATURE_SPEC v1, so no extra parsing is needed.

| Metric | Definition | Source feature |
|---|---|---|
| Lines of code (LOC / SLOC) | Physical lines / non-blank non-comment lines | `loc`, `sloc` |
| Cyclomatic complexity (CC) | McCabe complexity (lizard) | `cyclomatic` |
| Max nesting depth | Deepest block nesting | `max_nesting` |
| Parameters | Formal parameter count | `n_params` |
| Halstead volume (V) | `N · log2(n)` | `halstead_volume` |
| Halstead difficulty | `(n1/2) · (N2/n2)` | `halstead_difficulty` |
| Comment ratio | Comment lines ÷ LOC | `comment_ratio` |
| **Maintainability Index (MI)** | `MI = max(0, 100 × (171 − 5.2·ln V − 0.23·CC − 16.2·ln SLOC) / 171)` (normalized 0–100 form); undefined (null) when V or SLOC is 0 | Derived |

MI is shown with a band: ≥ 65 good, 40–64 moderate, < 40 hard to maintain. MI is **not** a model feature (it is a combination of existing features).

---

## 3. Scan-Level Summaries

| Summary | Computation |
|---|---|
| Mean / max CC | Over model-scored units |
| Units with CC > 15 | Count |
| Median MI | Over units with defined MI |
| Largest function | Max SLOC with its name |

Per-unit metrics are stored from R1 in `scan_units.metrics` (`{ loc, sloc, cc, nesting, params, mi }`, [DATABASE_SCHEMA §6.15](../architecture/DATABASE_SCHEMA.md)); the scan-level `scans.qualitySummary` is added by a migration with the R2 feature ([DATA_MIGRATION](../data/DATA_MIGRATION.md)).

---

## 4. Quality Rules (`quality` pack)

| Rule ID | Threshold † | Severity | Kind |
|---|---|---|---|
| `quality.high-complexity` | CC > 15 | low | quality |
| `quality.deep-nesting` | Max nesting > 5 | low | quality |
| `quality.long-function` | SLOC > 100 | low | quality |
| `quality.many-params` | Parameters > 7 | low | quality |

| Rule | Detail |
|---|---|
| QM-1 | Quality findings have `kind: quality`, category `maintainability` |
| QM-2 | Excluded from risk scores, severity counts in the risk hero, PR bot comments and weakness insights; shown under a "Quality" filter (off by default in the issue list, on in the Models units table) |
| QM-3 | Not counted in rule-signal features (FEATURE_SPEC rows 42–45 count security and bug rules only) |
| QM-4 | Thresholds are configuration, published in `/config` |

---

## 5. Where Metrics Appear

| Place | What | Release |
|---|---|---|
| Scan › Models › units table | LOC, CC, nesting, MI columns | R1 (CC, LOC), R2 (MI) |
| Issue drawer for model findings | Metrics of the unit next to SHAP factors | R2 |
| Scan header | Quality summary chip ("3 complex functions") | R2 |
| Explain tab | Metrics explain SHAP factors in plain words | R2 |

---

## 6. Tests

| Test | Command |
|---|---|
| MI formula on hand-computed cases (incl. V = 0 ⇒ null) | `cd apps/ml && uv run pytest tests/unit/metrics` |
| Quality findings excluded from risk | `uv run pytest tests/unit/models/test_risk.py -k quality` · `pnpm --filter gateway test:unit -- personalize` |
