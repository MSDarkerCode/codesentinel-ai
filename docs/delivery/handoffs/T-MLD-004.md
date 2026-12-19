## Handoff: T-MLD-004 Train XGBoost and Gradient Boosting with Optuna; MLflow tracking
- **From:** DA-ML (session 2026-12-19) → **To:** HU-OWNER (PR review), then DA-ML (T-MLD-005, T-MLD-006)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLD-004-train-xgboost-and-gradient-boosting-with

### What was done
- Features stage `ml-research/data/features.py` (+ `_features.py`): one vector per row through the serving path (`prepare(code, "c")`, `run_rules`, `contexts_for(scored_only=False)`, `extract`). Writes `data/processed/S-A/{split}.features.parquet` and `{split}.excluded.parquet` (uid, reason; git-ignored). New data versions `data-2026.12.3` and `data-2026.12.4` (same fingerprints; 12.4 adds the constant-feature check). Counts only.
- Trainer `ml-research/train/trees.py` (+ `_data.py`): Optuna TPE seed 42, MedianPruner, `StratifiedGroupKFold(5)` by `commit_id`, PR-AUC objective, MLflow file store (`mlflow-skinny`, `ml-research/mlruns`, git-ignored). Outputs per model: `model.ubj` or `model.joblib`, `params.json`, `metrics.json`, `importance.json`, `cv_results.csv`, `optuna.db`, `valid_pred.parquet`, `stage.json`.
- Tests (`ml-research/tests/unit/test_features_stage.py`, `test_trees.py`): MLT-07 byte-identical parity, the unit rule, the exclusion accounting, MLT-13 feature order, EP-1 (test split refused), reproducibility, resume, pruner, clean-tree refusal, fingerprint tamper, no code in outputs.
- Docs: MODEL_TRAINING §3 and §5 (as built), DATASET_SPECIFICATION §5.3 and §5.7, DEPENDENCIES (4 rows), CHANGELOG, `tasks_data.py` (T-MLD-006 scope).

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test`; **integration skipped (Docker not running)**. `ml-research`: 113 tests. The clean-clone run before the push covers the integration suites.
- Mutation checks (10): drop the grouping, early-stopping metric, test split allowed, serving trees off by one, unit rule without the unscored check, silently dropped rows, wrong no-skill F1, empty constant list, MCC taken at 0.5 instead of the best-F1 threshold: all caught. Two survivors at first (MCC threshold, 2-statement module); a test was added for each. One mutant still survives and is equivalent: `_module_unit` only returns a unit with `scored=True`, so the `not scored` guard in `_features.py` cannot fire.
- Results (commands: `cd ml-research && uv run python train/trees.py --model xgboost --setup S-A --trials 50 --jobs 0 --out build/xgboost`, same with `--model gboost --trials 30 --out build/gboost`; data-2026.12.4, commit da63b84 for the search, final fit rerun at the later commit with identical numbers). **Valid metrics are optimistic** (early stopping and later calibration and thresholds use the valid split); the unbiased number is T-MLD-006's single test run.

| Valid metric | XGBoost | Gradient Boosting | No-skill |
|---|---|---|---|
| CV mean PR-AUC (train, 5 folds) | 0.5225 | 0.5158 | n/a |
| PR-AUC | 0.5242 | 0.5143 | 0.4287 |
| ROC-AUC | 0.5674 | 0.5582 | 0.5 |
| Best F1 (threshold) | 0.6011 (0.292) | 0.6019 (0.335) | 0.6001 (flag all) |
| MCC at best-F1 threshold | 0.038 | 0.056 | 0 |
| Valid rows flagged at that threshold | 99.2% | 97.7% | 100% |
| F1 / accuracy at 0.5 | 0.461 / 0.550 | 0.325 / 0.581 | n/a |
| Log loss | 0.6804 | 0.6733 | n/a |
| Trials complete / pruned | 32 / 18 | 21 / 9 | n/a |
| Search wall time | 54.6 s | 1,726.8 s (28.8 min) | n/a |

- **Best F1 is no better than flagging everything** (0.601 and 0.602 vs 0.600; MCC 0.04 and 0.06). PR-AUC is about 0.09 over no-skill, ROC-AUC about 0.56. The 49 features carry a weak signal on Devign. This is reported as measured (A-08, EP-5); there is no numeric target for the trees alone.
- Top 10 features. XGBoost (mean gain per split, so rare features can rank high): api_copy 4.4%, loc 4.1%, avg_id_len 3.6%, sloc 3.5%, n_loops 3.4%, halstead_difficulty 3.3%, n_statements 3.2%, n_branches 3.2%, alloc_free_delta 3.0%, n_casts 3.0%. Gradient Boosting (impurity): avg_id_len 12.7%, loc 10.5%, halstead_difficulty 9.5%, literal_ratio 5.7%, halstead_effort 5.0%, sloc 5.0%, comment_ratio 4.1%, halstead_volume 3.9%, n_unique_ids 3.9%, n_params 3.9%. XGBoost spreads importance almost evenly; both models lean on size and naming features, which is what a weak signal looks like.
- Reproducibility: `--model xgboost --trials 2 --jobs 0` twice gave identical `cv_results.csv`, `params.json`, `metrics.json`, `importance.json`, `valid_pred.parquet`. Rerunning both full searches resumed from `optuna.db` and gave identical metrics.
- Features stage (command: `uv run python data/features.py --setup S-A`, 108 s). All splits are under the 10% gate:

| Split | In | Out | Excluded | TOO_SMALL | SYNTAX | LINES | NO_UNIT | MINIFIED |
|---|---|---|---|---|---|---|---|---|
| train | 20,556 | 19,233 | 1,323 (6.44%) | 683 | 582 | 43 | 14 | 1 |
| valid | 2,732 | 2,524 | 208 (7.61%) | 130 | 73 | 3 | 2 | 0 |
| test | 2,732 | 2,539 | 193 (7.06%) | 119 | 68 | 5 | 1 | 0 |

- Constant over the kept train rows (warning in the data report): `api_deserialize`, `api_sql_concat`, `api_html_sink`, `lang_c`, `lang_cpp`, `lang_python`, `lang_javascript`. The four `lang_*` columns are constant because Devign is all C; the three `api_*` columns never occur in Devign train. The models cannot learn them here (and `lang_*` carry no signal until non-C data exists).

### Interfaces produced or changed
- `featurize(code, language) -> RowFeatures(vector, reason, language)`; reasons are `TOO_SMALL`, `UNIT_CAP`, `NO_UNIT` or `CODE:REASON`.
- XGBoost serving must use `iteration_range=(0, n_trees)` (`n_trees = best_iteration + 1`, in `params.json`). `booster.feature_names` is set to the spec names (MLT-13).
- **Serving (T-MLS-004, T-MLD-008) must pin scikit-learn 1.10.0** (and xgboost 3.4.1): `model.joblib` only loads with the same scikit-learn. `stage.json` records the library versions and the sha256 of the model file.
- Dependencies added to `ml-research` (all older than a day at install; licences checked): xgboost 3.4.1 exact (2026-08-15, Apache-2.0), scikit-learn 1.10.0 exact (2026-12-09, BSD-3-Clause), optuna >=5.1.0,<6 (2026-11-16, MIT), mlflow-skinny >=3.18.2,<4 (2026-12-17, Apache-2.0).

### Decisions made (and why)
- One unit rule for train, valid and test: the vector of the unit the service would score (first non-module unit, else the module unit, else excluded). Rejected rows are excluded and counted with the typed reason. `whole_text_context` is never used.
- `ml-research/train/trees.py`, not the card's `training/train_trees.py` (docs path wins).
- Final fit uses one thread; tuning uses `--jobs` (0 = all cores; XGBoost hist is deterministic on CPU, proven above).
- `MLFLOW_ALLOW_FILE_STORE=true` is set by the script because MLflow marks the file store as maintenance mode; MLflow suggests SQLite instead. Revisit if a later MLflow release removes the file store.

### Deviations (owner may override)
- Assumption: valid-split early stopping stays; reported as optimistic everywhere.
- Rule-pack and feature rows are Devign-only (setup S-A). **Big-Vul stays deferred (D-013).**

### Known issues / limitations
- **Exclusion shift:** excluded train rows are 60.7% positive against 46.3% of all train rows; the kept train rate is 45.3% (valid 42.9% kept vs 43.5% in; test 45.6% vs 45.9%). TOO_SMALL and SYNTAX rows lean positive, so a model scored only on kept rows sees a slightly easier-to-miss class balance. T-MLD-006's full-split fallback must account for it (DATASET_SPECIFICATION §5.7).
- Gradient Boosting search took 28.8 minutes; a larger budget needs the owner's separate terminal (`caffeinate -i`).
- Calibration, SHAP importance and `card.md` are T-MLD-006 and T-MLD-008, not done here.
- `_fingerprint` in `features.py` duplicates `_data.fingerprint`; harmless, fold later.

### Next steps
1. Owner reviews and squash-merges the PR.
2. **T-MLD-006 must not adopt the "Balanced" threshold (best F1) without checking it.** On this data the best-F1 point collapses to "flag almost everything" (99.2% and 97.7% of valid rows, MCC 0.04 and 0.06, F1 equal to flag-all). Check every candidate threshold against the share of units flagged and MCC, and pick the operating points from precision at a usable flagged share, not from F1 alone.
3. T-MLD-005 (CodeBERT) is separate; T-MLD-009 gives measured rule confidence.

### Watch out for
- Any change to the rule pack, the unit rule or the feature spec changes the vectors: regenerate `data-*` and retrain.
- The tree must be clean (no tracked changes) when training, or `trees.py` refuses.
- Ownership check flags `docs/architecture/DEPENDENCIES.md` (DA-LEAD); required reviewers DA-DOC and HU-OWNER. Recorded here and in the PR body only.

### Proposed new tasks (out of scope here)
- Consider a feature-signal investigation task if T-MLD-006's test run confirms the weak signal (for example unit-level labels instead of function-level only).
