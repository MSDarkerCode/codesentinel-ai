# Licence Memo: Static-Rule Sources and Training Datasets (T-RUL-001)

| Field | Value |
|---|---|
| Prepared by | DA-SEC (T-RUL-001) |
| Date | 2026-12-17 (terms read on this date) |
| For decision by | Manav Sharma, T-HUM-004 (A-12, C-BUS-05) |
| Scope | Rule sources for the deep tier ([ADR-0012](../docs/architecture/ADR/0012-static-analysis-engine.md)): Semgrep rule sets, Bandit, the Semgrep engine (§2–§5). Training datasets L-01 Devign and L-02 Big-Vul (§6; owner-approved scope extension) |
| Status | **Approved by the owner on 2026-12-17 (T-HUM-004, D-013)**, except L-02 Big-Vul, which is **deferred** (see §8) |

This memo is a technical reading of the published terms, not legal advice. Quotes are short; the linked pages are authoritative. Where a source could not be read, the row says so and defaults to **not allowed**.

## 1. Facts about this project's use

- Hosted, free, non-commercial tool (A-12) that third parties (signed-in users) submit code to.
- Semgrep and Bandit run only on the async deep path, as separate subprocesses, no network ([STATIC_ANALYSIS_DESIGN §4](../docs/analysis/STATIC_ANALYSIS_DESIGN.md)).
- Findings from the rules are shown to users, so the rules are used **to provide a service to others**.

## 2. Candidate sources

| ID | Candidate | Licence | Source read | Allowed in this project? |
|---|---|---|---|---|
| R-1 | Semgrep Registry / `semgrep-rules` community rules (for example `p/security-audit`, `p/owasp-top-ten`, `p/python`) | **Semgrep Rules License v1.0** (custom, not SPDX; "Last updated: December 13th, 2024") | [LICENSE](https://github.com/semgrep/semgrep-rules/blob/develop/LICENSE) → [terms](https://semgrep.dev/legal/rules-license) | **Not allowed** (see §3) |
| R-2 | Semgrep Pro rules (proprietary registry rules) | Proprietary; outside the `semgrep-rules` repo | `semgrep-rules` README | **Not allowed** (not reviewed; no terms read; default deny) |
| R-3 | Bandit built-in checks (plugins/tests) | **Apache-2.0** | [LICENSE](https://github.com/PyCQA/bandit/blob/main/LICENSE), README "Apache license" | **Allowed**, with notices |
| R-4 | Semgrep engine (OSS CLI) | **LGPL-2.1** (the file does not say "only" or "or later") | [LICENSE](https://github.com/semgrep/semgrep/blob/develop/LICENSE) | **Allowed** as a separate executable, with notices (see §4) |
| R-5 | Our own rules: tree-sitter queries and own Semgrep YAML written from CWE descriptions | Project licence | n/a | **Allowed**; this is the fallback in ADR-0012 and A-12 |
| R-6 | Third-party rule repos by other organisations (for example security vendors' Semgrep packs) | Not reviewed | n/a | **Not allowed** until each is reviewed and added to this memo |

## 3. Why R-1 is not allowed

The Semgrep Rules License v1.0 grants a "non-exclusive, royalty-free, worldwide, non-sublicensable, non-transferable license to use the rules", but limits it:

- "You may use the rules only for your own internal business purposes."
- "This license does not allow you to distribute the rules, or to make them available to others as a service."
- Violation ends the licence automatically; modified copies must carry prominent notices and the licensing notices may not be removed.

There is no "non-commercial" wording, so A-12 ("non-commercial") does **not** help: the limit is internal use versus offering to others. A hosted tool whose users get results from the rules is, on the plain reading, making the rules available as a service. Whether the findings-only exposure counts is an interpretation question for counsel; this memo takes the cautious reading. Not verified: the registry pack pages and `docs.semgrep.dev` rules-licence page could not be read (404 / empty), and subdirectories of `semgrep-rules` were not checked for different licences.

## 4. Conditions for the allowed sources

| Source | Conditions |
|---|---|
| Bandit (R-3) | Keep the licence text and notices in `THIRD_PARTY_NOTICES.md` (LIC-5). The README makes no separate statement for its plugins; the repository licence covering them is an inference. Python files only |
| Semgrep engine (R-4) | Run as a separate executable, never linked. List it in `THIRD_PARTY_NOTICES.md`. The LGPL has no network-use clause, so running it in a hosted service does not by itself trigger source obligations. If an image containing Semgrep is ever **distributed** (for example a public registry image), the LGPL source-offer terms apply and must be checked then. Run with `--config <our own rules dir>` and `--metrics=off` only; never `--config p/...` or `auto`, which would fetch R-1 |
| Own rules (R-5) | Written from public CWE descriptions and our own examples, never copied or adapted from R-1, R-2 or R-6 ([STATIC_ANALYSIS_DESIGN §7](../docs/analysis/STATIC_ANALYSIS_DESIGN.md)) |

## 5. Recommendation

1. **Rule sources for the deep tier: R-3 (Bandit), R-4 (engine) and R-5 (own rules).** Use no Semgrep registry rules (R-1, R-2) and no R-6 source. This is the existing fallback (A-12, ADR-0012, PRD §10 "Own rules only"), so no ADR change is needed; the Semgrep engine's breadth will come from our own Semgrep YAML rules.
2. **Alternative the owner may choose:** ask Semgrep in writing for permission to use R-1 in this hosted tool. Until a written grant exists and is added here, R-1 stays not allowed. This is an owner action (no agent contacts third parties on the project's behalf).
3. **Enforcement (proposed, for T-MLS-007):** `sources.yaml`-style allow-list for rule sources and a test that fails if any rule file lacks an approved-source tag, or if the Semgrep command line contains a registry config.

## 6. Training datasets (L-01, L-02)

Terms read on 2026-12-17. Same limits as above: technical reading, not legal advice; anything not verified is listed and defaults to the cautious reading. Register rows: [DATASET_LICENSES](../docs/ml/DATASET_LICENSES.md) L-01, L-02.

### 6.1 L-01 Devign via CodeXGLUE defect detection

| Item | Finding | Source |
|---|---|---|
| Licence of the copy we download | **C-UDA** (Computational Use of Data Agreement). HF card metadata tag `c-uda`; "Licensing Information: Computational Use of Data Agreement (C-UDA) License." | [HF card](https://huggingface.co/datasets/google/code_x_glue_cc_defect_detection) |
| Same statement upstream | CodeXGLUE README: "Our codes follow MIT License." and "Our datasets follow Computational Use of Data Agreement (C-UDA) License." | [CodeXGLUE README](https://github.com/microsoft/CodeXGLUE) |
| **Conflict** | The repo file `Data_LICENCE` contains **CC0 1.0** text, not the C-UDA. Not resolved which governs the data; both are permissive for our use, so the conflict does not change the recommendation | [Data_LICENCE](https://github.com/microsoft/CodeXGLUE/blob/main/Data_LICENCE) |
| C-UDA terms | §2.1 use "solely for Computational Use" (analysis by a computer, §5.1). §1.1 may use, modify and distribute the Data for Computational Use. §2.2 no restriction on "Results"; §5.5 treats models trained on the Data, without more than a de minimis portion of it, as Results. §3.1 redistribution of the Data needs attribution and binding recipients to the C-UDA. No commercial-use clause found. The agreement says it should not be described as an open data licence. Repo archived 2026-06-11 (read-only) | [C-UDA-1.0](https://github.com/microsoft/Computational-Use-of-Data-Agreement/blob/master/C-UDA-1.0.md) |
| Original Devign release | No data licence stated on the paper page or the project page; data is a Google Drive link | [arXiv 1909.03496](https://arxiv.org/abs/1909.03496), [project page](https://sites.google.com/view/devign) |
| Content | 27,318 functions (FFmpeg, QEMU), 21,854 / 2,732 / 2,732 split; fields `id`, `func`, `target`, `project`, `commit_id`; Parquet, 22.3 MB | HF card |

**Allowed (proposed):** download from the pinned HF revision; training, validation, calibration and benchmark evaluation; publishing aggregate metrics, counts and hashes; shipping models trained on it (Results, §2.2/§5.5). **Not allowed:** committing, publishing or serving raw or processed functions; baking data into images; any use beyond computational use. If raw data were ever redistributed, the C-UDA terms in §3.1 would apply. This matches L-01 "No raw data; IDs and aggregate results only".

**Not verified:** whether the Devign authors licensed the underlying data to Microsoft on C-UDA terms (no statement found); the HF "Files and versions" tab and the CodeXGLUE `dataset/` folder; the CC0 versus C-UDA question above.

### 6.2 L-02 Big-Vul

| Item | Finding | Source |
|---|---|---|
| Licence | Repo has a `LICENSE` file: **MIT**, "Copyright (c) 2020 ZeoVan". The README does not say whether it covers the dataset files or only the code, and gives no data-use or redistribution terms | [authors' repo](https://github.com/ZeoVan/MSR_20_Code_vulnerability_CSV_Dataset) |
| Provenance | CVE entries (2002–2019) scraped from CVE Details; commit messages and source files collected from public project repositories, each with its own upstream licence | same README |
| Hosting | Main CSV `all_c_cpp_release2.0.csv` in the repo; other files on Google Drive. No revision to pin, so integrity rests on the recorded sha256 (see `ml-research/data/README.md`) | same README |
| Paper | MSR 2020, Fan, Li, Wang, Nguyen. Page returned 403, so any data-availability statement was **not read** | [ACM](https://dl.acm.org/doi/10.1145/3379597.3387501) |

**Allowed (proposed, conditional on the owner accepting the residual risk below):** training only after dedup against all Devign splits (ADR-0011); never in validation or test; the non-commercial, no-redistribution use in A-12. **Not allowed:** committing, publishing or serving raw or processed functions; shipping the data in any image; use in benchmark splits.

**Residual risk the owner must accept or reject:** no data-specific terms exist; MIT may not cover the data; the function bodies and CVE text come from third parties with their own licences, and the CVE Details terms were not checked. Our use is local, non-commercial and never redistributes the data, which keeps exposure low but does not remove it.

**If the owner does not accept the risk:** LIC-6 fallback, Devign-only training. ADR-0011 already reports a Devign-only setup on the same test split, so the headline benchmark is unaffected; only the augmented setup is dropped. In that case set `bigvul` to stay `approved: false` in `ml-research/data/sources.yaml`.

### 6.3 Effect on the acquisition scripts (T-MLD-001)

Both sources stay `approved: false` in `ml-research/data/sources.yaml` until the owner decides in T-HUM-004. After approval, fill the file lists and the Devign commit revision, set `approved: true`, and run each script with `--record`.

## 7. Not covered by this memo

- Models and KB sources (L-03 – L-07), tree-sitter grammars (L-08).
- Corpus snippets and fix pairs derived from the datasets (L-07); they need their own per-source review.

## 8. Decision requested (T-HUM-004)

| Item | Proposed decision |
|---|---|
| R-1, R-2, R-6 | Not allowed; own rules only |
| R-3 Bandit | Allowed (Apache-2.0) |
| R-4 Semgrep engine | Allowed as a separate executable (LGPL-2.1) |
| R-5 Own rules | Allowed |
| L-01 Devign (CodeXGLUE copy, C-UDA) | Allowed for computational use: training, evaluation, aggregate metrics; no redistribution |
| L-02 Big-Vul | Allowed for training only, **if** you accept the residual risk in §6.2; otherwise Devign-only (LIC-6) |

### Owner decision (2026-12-17, D-013)

| Item | Decision |
|---|---|
| R-1, R-2, R-6 | Not allowed; own rules only. The owner has not asked Semgrep and will not for now |
| R-3 Bandit | Allowed (Apache-2.0), with notices |
| R-4 Semgrep engine | Allowed as a separate executable; own rules directory and `--metrics=off` only |
| R-5 Own rules | Allowed |
| L-01 Devign | Allowed for computational use only (training, validation, calibration, aggregate metrics); no redistribution |
| L-02 Big-Vul | **Deferred.** The owner has not decided on the residual risk in §6.2. Treated as not approved: `bigvul` stays `approved: false` in `ml-research/data/sources.yaml` and training is Devign-only (LIC-6) until the owner decides. A later approval needs a new decision entry |
