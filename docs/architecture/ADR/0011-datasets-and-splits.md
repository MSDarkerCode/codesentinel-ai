# ADR-0011: Training on Devign + Big-Vul (deduplicated); benchmarking on the Devign test split

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-02, A-07, NFR-ML-01, C-BUS-04 |

## Context

The headline benchmark should be comparable with published results, but more training data may help. Duplicate and near-duplicate functions across datasets cause leakage.

## Decision

1) Use the official **CodeXGLUE Devign** train/valid/test split as the **benchmark** (test split never used for tuning). 2) Add **Big-Vul** functions to training only, after **deduplication** against all Devign splits using normalized-token hashing (and near-duplicate removal by MinHash with Jaccard ≥ 0.9). 3) Report two setups: *Devign-only* (comparable) and *Devign+Big-Vul* (augmented), both on the Devign test split. 4) Record dataset revisions and hashes. 5) Confirm licences before use; never redistribute raw data.

## Alternatives Considered

- Devign only: smaller training set.
- Random re-split of a merged dataset: breaks comparability and invites leakage.

## Consequences

- (+) Comparable headline numbers and a fair test of extra data.
- (−) More preprocessing work; class balance differs between datasets (handled with class weights).

## Related

[requirements/ASSUMPTIONS A-07](../../requirements/ASSUMPTIONS.md), [INTEGRATIONS §8](../INTEGRATIONS.md)
