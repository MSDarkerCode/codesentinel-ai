# Model Versioning: Versions, Lifecycle, Promotion and Rollback

| Field | Value |
|---|---|
| Document ID | ML-13 |
| Version | 1.0 (Draft) |
| Owner | DA-ML · Manav Sharma (approves promotions) |
| Date | 2026-12-16 |
| Related | [MODEL_REGISTRY](MODEL_REGISTRY.md) · [MODEL_TRAINING](MODEL_TRAINING.md) · [MODEL_EVALUATION §10](MODEL_EVALUATION.md) · [API_CONTRACTS §7](../architecture/API_CONTRACTS.md) · [REDIS_DESIGN §6 TTL-5](../architecture/REDIS_DESIGN.md) · FR-ML-10 · NFR-ML-05 · NFR-ML-06 |

---

## 1. What Is Versioned

| Thing | Version format | Example | Where recorded |
|---|---|---|---|
| Model set | `YYYY.MM.patch` | `2027.01.0` | Manifest, every ML response, every scan, Gateway cache keys |
| Each model | SemVer `MAJOR.MINOR.PATCH` | `codebert 1.1.0` | Manifest, model card, `/v1/models` |
| Feature spec | `vN` | `v1` | Manifest, tree models' `params.json` |
| Rule pack | `YYYY.MM` | `2027.01` | Manifest, scans |
| Risk formula | `risk-N` | `risk-1` | Manifest, scans |
| Dataset | `data-YYYY.MM.n` | `data-2027.01.1` | Manifest, MLflow runs |
| Manifest schema | integer | `manifest_version: 1` | Manifest |
| ML API | path `/v1` | `/v1/analyze` | Contract (`ml.yaml`) |

---

## 2. Model-Set Version Rules

| Change | New model set? | Bump |
|---|---|---|
| Any model retrained or replaced | Yes | `YYYY.MM` of release month; `patch` resets to 0 in a new month, else +1 |
| Calibrator, ensemble weights or thresholds changed | Yes | +patch |
| Rule pack changed (affects rule-signal features and findings) | Yes | +patch |
| Feature spec changed | Yes (tree models retrained) | new month or +patch |
| Grammar or tokenizer version changed | Yes (preprocessing changes inputs) | +patch, retrain if the data report shows unit/feature changes |
| Service code change that does not alter outputs | No | — |
| Service code change that alters outputs for the same input (e.g. segmentation fix) | Yes | +patch (golden tests must be updated in the same PR) |

The model set is the **cache boundary**: any change that can alter an analysis result for the same code MUST produce a new `model_set`, because Gateway cache keys include it (BR-1.4).

---

## 3. Per-Model SemVer Rules

| Bump | When | Example |
|---|---|---|
| **MAJOR** | Input contract changes: new feature spec, different tokenizer or window scheme, different architecture | Trees on FEATURE_SPEC v2 → `xgboost 2.0.0` |
| **MINOR** | Retrained on new data or with new hyperparameters; same inputs | Trained on S-B instead of S-A → `codebert 1.1.0` |
| **PATCH** | Same trained weights, different packaging: re-export, re-quantization, re-calibration | New temperature → `codebert 1.0.1` |

---

## 4. Lifecycle

```mermaid
stateDiagram-v2
    [*] --> candidate: build_bundle.py
    candidate --> rejected: gate fails / owner rejects
    candidate --> approved: gate passes + owner approval (T-HUM-008 / later releases)
    approved --> staging: image built with MODEL_SET, deployed to staging
    staging --> deployed: smoke + golden + latency checks pass in staging
    staging --> approved: staging checks fail (fix deploy, not the bundle)
    deployed --> retired: replaced by a newer deployed set
    retired --> deployed: rollback
    rejected --> [*]
```

| State | Meaning | Who moves it |
|---|---|---|
| `candidate` | Bundle built and verified; test run done | DA-ML |
| `approved` | Gate passed, owner approved; may be deployed | Owner (`publish.py`) |
| `staging` | Running in staging | CI deploy |
| `deployed` | Serving production | CI deploy after staging checks + owner go |
| `retired` | Previously deployed; kept for rollback (last 2 retired sets are kept) | Automatic on replacement |
| `rejected` | Not to be deployed; kept for the record | Owner |

### 4.1 Promotion checklist

- [ ] `verify_bundle.py` passes; manifest schema valid
- [ ] Benchmark report and gate report attached ([MODEL_EVALUATION §9–§10](MODEL_EVALUATION.md))
- [ ] Model cards complete
- [ ] Owner approval recorded in [DECISIONS](../delivery/DECISIONS.md)
- [ ] Staging: `/readyz` green, golden suite (`DS-3`) green against the running service, latency benchmark within budget
- [ ] CHANGELOG entry under **Models/AI**

---

## 5. Compatibility Rules

| Rule | Detail |
|---|---|
| CV-1 | A model set declares the pipeline versions it was trained with (`pipeline.*` in the manifest). The service refuses to load a set whose `feature_spec`, `rule_pack` or `ml_app_commit`-compatible pipeline version differs from its own build (readiness fails) |
| CV-2 | The ML image pins one model set (`MODEL_SET` build arg); service code and model set are released together |
| CV-3 | ML API stays `/v1` and additive: new model sets may add response fields, never remove or rename (API_CONTRACTS §7) |
| CV-4 | Gateway code MUST NOT depend on a specific model set (weights, thresholds and names come from responses / `/v1/models`) |
| CV-5 | Stored scans keep their `modelSet`; re-evaluating an old scan's policy uses the thresholds stored with that scan, not the current set's |

---

## 6. Deployment and Cache Effects

1. Deploy ML with the new image (rolling; both old and new pods may serve for a few minutes, each reporting its own `model_set`).
2. The Gateway refreshes `cs:ml:modelset` within 60 s; new requests use new cache keys; old entries expire by TTL (no mass delete).
3. Responses are internally consistent per request (one pod handles one request).
4. History shows each scan's model set; the diff view warns when parent and child scans used different sets (BR-4.4).

---

## 7. Rollback

Full procedure (all components, drills): [ROLLBACK_PLAN](../operations/ROLLBACK_PLAN.md).

| Trigger | Action | Time |
|---|---|---|
| Error rate or latency regression after deploy | Redeploy the previous image (previous `MODEL_SET`) | Minutes |
| Quality issue found later | Mark the set `rejected` in the index, redeploy previous; write a DECISIONS entry | Minutes |

Because cache keys include the model set, rollback needs no cache cleanup: the previous set's entries may still be warm.

---

## 8. Commands

| Task | Command |
|---|---|
| Show the deployed model set | `uv run python ml-research/registry/list.py --status deployed` |
| Build the ML image for a set | `docker build -t codesentinel-ml:2027.01.0 --build-arg MODEL_SET=2027.01.0 apps/ml` |
| Promote to deployed (CI) | Merge the PR that bumps `infra/ml/MODEL_SET` to the approved version; CI deploys staging, runs checks, then production after owner approval |
| Roll back | Revert that PR (restores the previous `MODEL_SET`), CI redeploys |
