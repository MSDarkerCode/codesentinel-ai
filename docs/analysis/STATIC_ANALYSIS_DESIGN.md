# Static Analysis Design: Rule Engine and Methodology

| Field | Value |
|---|---|
| Document ID | CA-04 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (engine, rules) · DA-DOC (rule docs) · DA-SEC (licence review) |
| Date | 2026-12-16 |
| Code | `apps/ml/app/pipeline/rules/` · rule packs `rules/packs/{pack}/{rule-id}.yaml` · docs `rules/docs/{rule-id}.md` |
| Related | [ADR-0012](../architecture/ADR/0012-static-analysis-engine.md) · [VULNERABILITY_DETECTION](VULNERABILITY_DETECTION.md) · [BUG_DETECTION](BUG_DETECTION.md) · [CODE_QUALITY_METRICS §4](CODE_QUALITY_METRICS.md) · [INFERENCE_PIPELINE §3](../ml/INFERENCE_PIPELINE.md) · T-MLS-003, T-MLS-007, T-RUL-001, T-RUL-002 |

---

## 1. Two Tiers

| Tier | Engine | When | Rules | Output |
|---|---|---|---|---|
| **Fast** | Own engine: tree-sitter queries + small Python predicates, in-process | Every analysis (snippet, upload, repo, PR) | Own rules: ~20 per language at R1 | `source: rule`, `engine: fast` |
| **Deep** | Semgrep (OSS engine) and Bandit, sandboxed subprocess | Async batches with `engine: "full"` only | Third-party rule sets **only after licence approval** (A-12); otherwise own Semgrep rules | `source: rule`, `engine: semgrep\|bandit` |

Fast rules also feed the rule-signal features of the tree models ([FEATURE_ENGINEERING §2](../ml/FEATURE_ENGINEERING.md), rows 42–45), so the fast pack is versioned inside the model set.

---

## 2. Rule Anatomy

```yaml
# rules/packs/c-core/c.unsafe-strcpy.yaml
id: c.unsafe-strcpy
version: 1
languages: [c, cpp]
kind: security                    # security | bug | quality
category: memory-safety           # CODE_ANALYSIS_SPECIFICATION §3.1
cwe: CWE-120
severity: high
confidence: 0.60                  # estimated (prior) until T-MLD-009 measures it on the known-good suite (§6)
confidence_basis: prior           # prior | measured
origin: own                       # own rules only (§7)
message: "strcpy copies '{src}' into '{dst}' without checking its length."
remediation: "Check the length first or use a bounded copy such as snprintf or strlcpy."
query: |
  (call_expression
     function: (identifier) @fn (#eq? @fn "strcpy")
     arguments: (argument_list (_) @dst (_) @src)) @match
predicate: null                   # optional predicate name from the registry (app/pipeline/rules/predicates*.py)
anchor: match                     # capture used for range + fingerprint anchor
references: ["https://cwe.mitre.org/data/definitions/120.html"]
tests:
  positive: ["c.unsafe-strcpy/pos_*"]      # under apps/ml/tests/unit/rules/fixtures/
  negative: ["c.unsafe-strcpy/neg_*"]
```

| Field rule | Detail |
|---|---|
| `id` | `{lang}.{slug}`, stable forever; renaming = new rule + deprecation |
| `message` | Plain language, ≤ 140 chars, may interpolate capture text (identifiers only, truncated to 40 chars) |
| `predicate` | For checks a query can't express (e.g. "destination is a fixed-size array", "format argument is not a literal") |
| `confidence` | Pack 2026.12 ships `0.60` with `confidence_basis: prior` (an estimate, not a measurement). T-MLD-009 replaces it with measured values in a later pack. It does not feed the risk score: `s_max` uses severity weights |
| Docs | Every rule has `rules/docs/{id}.md` (written by T-RUL-002; the lint checks them only when a docs folder is given) (what, why, fix, examples) used by the UI drawer and the AI knowledge base |

---

## 3. Execution (fast tier)

```
for each file:
  tree = parse(file)                                   # shared with segmentation
  for rule in pack.rules_for(language):                # queries compiled once at startup
      for match in rule.query.matches(tree.root):
          if rule.predicate and not rule.predicate(match, tree): continue
          emit Finding(rule, range=match[anchor], unit=innermost_unit(range))
dedupe(findings)                                       # same rule + overlapping range in a unit → one
```

| Property | Value |
|---|---|
| Budget | ≤ 30 ms p95 per typical snippet (all rules) |
| Determinism | Same input + same pack ⇒ same findings |
| Isolation | Predicates are pure functions; no I/O |
| Failure | A rule that raises is skipped for that file, logged with rule ID; others continue |

---

## 4. Deep Tier

| Item | Rule |
|---|---|
| Sandbox | Temp dir with the batch's files; subprocess with no network (`unshare`/container network none), CPU 30 s, memory 512 MB, read-only except temp |
| Semgrep | `semgrep scan --config <approved rules dir> --json --metrics=off --timeout 10` |
| Bandit | `bandit -r <dir> -f json -q` (Python files only) |
| Mapping | Tool severity → ours: Semgrep `ERROR`→high, `WARNING`→medium, `INFO`→low; Bandit `HIGH`→high, `MEDIUM`→medium, `LOW`→low; Bandit confidence `HIGH/MEDIUM/LOW` → 0.9/0.7/0.5; CWE from tool metadata; category from a mapping table (`rules/deep_mapping.yaml`), default `defect-risk` |
| Dedupe with fast tier | Same CWE (or category) and overlapping range ⇒ keep the fast-rule finding (has our message and docs) |
| Not used for | Features, snippet analysis, PR inline comments in R2 (PR uses fast tier for speed) |

---

## 5. Rule Packs and Versioning

| Pack | Languages | R1 size (target) |
|---|---|---|
| `c-core` | C, C++ | 20 |
| `cpp-core` | C++ | 1 in pack 2026.12 (`cpp.raw-new-no-delete`) |
| `py-core` | Python | 20 |
| `js-core` | JavaScript (TypeScript in R2) | 19 |
| `quality` | All | 4 metric rules (T-MLS-005) ([CODE_QUALITY_METRICS §4](CODE_QUALITY_METRICS.md)) |

Packs are released together as `YYYY.MM` (e.g. `2027.01`). A pack release changes fast findings and rule-signal features, so it creates a new model set ([MODEL_VERSIONING §2](../ml/MODEL_VERSIONING.md)). Rules can be **disabled** by default (`enabled: false`) without a version change only if they are not used as features (quality rules are excluded from features).

---

## 6. Rule Quality Bar

| Check | Threshold | When |
|---|---|---|
| Positive fixtures fire | 100% | CI |
| Negative fixtures don't fire | 100% | CI |
| Precision on known-good suite (DS-3) | No more than 1 hit per rule | CI |
| Fixture precision (`confidence` field) | ≥ 0.70 to ship; ≥ 0.90 for `high`/`critical` | Pack release |
| Runtime | ≤ 2 ms per rule per typical file | Benchmark |
| Docs | `rules/docs/{id}.md` exists with front matter validated | CI |
| Beta feedback | Rules with > 50% false-positive verdicts (≥ 10 verdicts) are reviewed ([FALSE_POSITIVE_HANDLING §5](FALSE_POSITIVE_HANDLING.md)) | Weekly in beta |

---

## 7. Licence Policy

Own rules are written from public weakness descriptions (CWE) and our own examples, not copied from third-party rule sets. Third-party rule sets (Semgrep registry rules, Bandit's plugins) are used only after T-RUL-001's licence memo and owner approval (T-HUM-004), and their licences are listed in `THIRD_PARTY_NOTICES`.

---

## 8. Commands

| Task | Command (from `apps/ml`) |
|---|---|
| Run all rule fixture tests | `uv run pytest tests/unit/rules` |
| Run one rule on a file | `uv run python -m app.pipeline.rules.run --rule c.unsafe-strcpy --file sample.c` |
| Validate pack files (and docs when a folder is given) | `uv run python -m app.pipeline.rules.lint` |
| Time the pack and each rule over a folder | `uv run python -m app.pipeline.rules.bench --dir DIR --language c` |
| Measure rule precision for a pack release | Not built yet (T-MLD-009) |
