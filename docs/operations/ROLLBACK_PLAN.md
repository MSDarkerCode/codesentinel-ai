# Rollback Plan

| Field | Value |
|---|---|
| Document ID | OPS-06 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA · Manav Sharma (decision) |
| Date | 2026-12-16 |
| Related | [DEPLOYMENT](DEPLOYMENT.md) · [MODEL_VERSIONING §7](../ml/MODEL_VERSIONING.md) · [DATA_MIGRATION](../data/DATA_MIGRATION.md) · [MERGE_STRATEGY §7](../delivery/MERGE_STRATEGY.md) · [FAILURE_HANDLING](FAILURE_HANDLING.md) |

Principle: **roll back code, roll forward data.** Images and model sets are immutable and can be redeployed in minutes; database changes are made backward compatible (expand/contract) so old code still runs against the new schema.

---

## 1. When to Roll Back

| Trigger | Decision |
|---|---|
| Post-deploy watch: 5xx > 5% or p95 > 2× baseline for 5 min | Automatic rollback (deploy workflow) |
| Smoke test fails after deploy | Automatic rollback |
| Functional bug with user impact and no fix within 1 h | Owner decides; default roll back |
| Model quality problem found later (FP spike, wrong findings) | Roll back model set (§4) |
| Security issue introduced by the release | Roll back immediately, then fix |

## 2. Rollback Targets

The deploy workflow records, per environment, in `deployments/<env>.json` (committed by the workflow to a `deployments` branch):

```json
{ "current": { "sha": "…", "gatewayImage": "…", "mlImage": "…", "modelSet": "…", "webDeployment": "…", "migrations": ["0006"] },
  "previous": { … } }
```

## 3. Code Rollback (per component)

| Component | Action | Time |
|---|---|---|
| Gateway API + Worker | Redeploy previous image SHA (`<host-cli> deploy gateway --image …:<prev-sha>`, same for worker) | ≤ 5 min |
| ML | Redeploy previous ML image (includes previous model set) | ≤ 10 min |
| Web | `vercel rollback <previous-deployment-url>` (instant alias switch) | ≤ 1 min |
| Config/flag | Revert the value; restart | ≤ 5 min |

Order: Web first if the bug is UI-only; otherwise Gateway/Worker → ML → Web (reverse of deploy only when the release added endpoints the old Web does not call: the old Web never calls new endpoints, so Web can always go first).

Workflow: `gh workflow run rollback.yml -f env=prod -f target=previous` performs the above and posts a summary.

## 4. Model-Set Rollback

1. Redeploy the previous ML image (§3).
2. Mark the bad set `rejected` in the model index ([MODEL_VERSIONING §7](../ml/MODEL_VERSIONING.md)).
3. No cache flush: cache keys include the model set; previous set's entries may still be warm.
4. Scans produced by the bad set keep their `modelSet` value; users can re-analyze. Add a DECISIONS entry.

## 5. Data and Migrations

| Situation | Action |
|---|---|
| Release ran only expand migrations | Nothing: old code ignores new fields/indexes |
| A migration wrote bad data | Roll forward with a fixing migration (`DATA_MIGRATION §8`) |
| A contract migration removed something the old code needs | Not allowed in the same release as code that stops using it (DEPLOYMENT §3 step 7); if it happened, restore affected collections from backup ([BACKUP_AND_RECOVERY §4](BACKUP_AND_RECOVERY.md)) |
| Redis key format changed | Keys are versioned (`v2:`); old code reads its own version; old keys expire by TTL |
| Queue job schema changed | Job payloads carry `schemaVersion`; workers accept current and previous version |

## 6. Rollback Drill

Before R1 and every milestone release, on staging:

1. Deploy release N, then N+1 with a deliberately failing smoke test (`SMOKE_FORCE_FAIL=1`).
2. Confirm automatic rollback to N within 10 min.
3. Confirm `/version` shows N and smoke passes.
4. Record time and issues in `reports/gameday-<date>.md`.

## 7. After a Rollback

- [ ] Open an issue with cause and evidence (traces, metrics)
- [ ] Revert or fix on `main` so the next deploy does not reintroduce the bug
- [ ] CHANGELOG entry under "Rolled back"
- [ ] Add a test that would have caught it
