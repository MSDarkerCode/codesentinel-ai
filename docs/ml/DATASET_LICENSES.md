# Dataset and Model Licences

| Field | Value |
|---|---|
| Document ID | ML-LIC-01 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC (memo) · DA-ML (records) · Manav Sharma (approval, T-HUM-004) |
| Date | 2026-12-16 |
| Status | Owner decision D-013 (2026-12-17): L-01 and L-09 (own rules only) approved, L-02 deferred; other third-party entries stay "verify" |
| Related | [DATASET_SPECIFICATION §2, §8](DATASET_SPECIFICATION.md) · [DEPENDENCIES §7](../architecture/DEPENDENCIES.md) (non-code assets) · [RAG_ARCHITECTURE §2](../ai/RAG_ARCHITECTURE.md) (KB sources) · C-BUS-04, C-BUS-05, A-12, OQ-26 · T-RUL-001, T-HUM-004 |

This register records the terms for every dataset, pretrained model and knowledge source the ML and AI layers use, and what each permits. Licence text is not reproduced here; each row links to the authoritative source to read. **No entry may be used beyond its "Allowed use" column.**

---

## 1. Register

| ID | Asset | Used for | Source to check | Licence / terms (as commonly published) | Allowed use in this project | Redistribute? | Status |
|---|---|---|---|---|---|---|---|
| L-01 | Devign (CodeXGLUE Defect Detection) | DS-1 training, validation, test | CodeXGLUE repo; HF dataset card `google/code_x_glue_cc_defect_detection` | Dataset card tags C-UDA; some mirrors list none | Computational use: training, validation, calibration and evaluation; report aggregate metrics | No raw data; IDs and aggregate results only | Approved (D-013, 2026-12-17) |
| L-02 | Big-Vul (MSR 2020) | DS-2 training augmentation | Authors' repository and paper | Repository terms | Not approved; Devign-only training (LIC-6) until the owner decides | No | Verify (deferred by owner) |
| L-03 | `microsoft/codebert-base` weights + tokenizer | Fine-tuning base; derivative shipped in ML image | HF model card (pinned revision `3b0952fe…`, recorded in `ml-research/data/sources.yaml`); the `microsoft/CodeBERT` GitHub repository | The HF model card states no licence; the `microsoft/CodeBERT` repository is MIT (checked 2026-12-19, T-MLD-005) | Fine-tune and serve the derivative; attribution in notices | Derivative weights inside our image only | Used under MIT per the code repository (T-MLD-005 plan, owner-approved); the owner may still confirm with the authors |
| L-04 | voyage-4-nano (if self-hosted embeddings are chosen) | Embeddings (R2) | HF model card | Apache-2.0 (per model card) | Serve; pinned revision | Inside image only | Verify revision |
| L-05 | Voyage API (`voyage-code-4`) | Embeddings via API (R2) | Provider terms | Commercial API terms | Send user code only after AI consent; no training on our data per provider settings | n/a | Verify terms |
| L-06 | MITRE CWE content | KB source KS-2 | CWE terms of use | Free use with attribution (per terms) | Excerpts in KB with attribution | Excerpts with attribution | Verify (OQ-26) |
| L-07 | Public fix pairs (from L-01/L-02 commits) | KB KS-4, EV-FIX | Upstream project licences per commit | Varies by upstream project | Only items whose upstream licence permits hosting excerpts | Excerpts only if permitted | Verify per source |
| L-08 | tree-sitter grammars | Parsing | Each grammar repo | Mostly MIT (verify per grammar) | Ship | Yes with notices | Verify |
| L-09 | Semgrep rule sets | Deep-tier rules | Registry rule licences | Vary; some restrict hosted use | Own rules, Bandit (Apache-2.0) and the Semgrep engine (LGPL-2.1, separate executable) only; Semgrep registry and Pro rules and other vendors' packs are not allowed | Own rules: yes. Third-party rules: no | Approved: own rules only (D-013, 2026-12-17) |
| L-10 | Project datasets DS-3 – DS-6 | Gates and fixtures | This repo | Own work (project licence) | Any project use | Yes | Approved |
| L-11 | Beta feedback export DS-7 | Threshold analysis | Users | Privacy notice + consent | Analysis only; not training (FR-MEM-05) | No | Approved by design |

## 2. Rules

| Rule | Detail |
|---|---|
| LIC-1 | Before downloading a third-party dataset, its row must exist here with the source to check; after reading the terms, DA-SEC fills "Licence / terms" and "Allowed use" in the memo `ml-research/LICENCE_MEMO.md`, and the owner approves (T-HUM-004) |
| LIC-2 | Raw third-party data is never committed to git, never baked into images, never served to users (corpus snippets only where L-07 permits) |
| LIC-3 | `ml-research/data/sources.yaml` and `ml-research/kb/sources.yaml` list allowed sources with licence IDs; `prepare.py` and the KB builder fail on any source not marked approved |
| LIC-4 | Every model card names the licence IDs of its training data and base model ([MODEL_CARD](MODEL_CARD.md)) |
| LIC-5 | `THIRD_PARTY_NOTICES.md` at the repo root lists every shipped third-party asset (L-03, L-04, L-08, L-09 and code dependencies) with attribution |
| LIC-6 | If terms are unclear or restrictive, use the fallback: Devign-only training (if L-02 is not permitted), own rules (if L-09 is not permitted), own KB entries (if L-06/L-07 are not permitted) |
| LIC-7 | The project is non-commercial (A-12); any change to that assumption re-opens every row |

## 3. Commands

| Task | Command |
|---|---|
| Check data sources against the register | `cd ml-research && uv run python data/prepare.py --check-licences` |
| Check KB sources | `cd ml-research && uv run python kb/build.py --check-licences` |
| Generate notices | `pnpm notices:generate` (SBOM + `sources.yaml` → `THIRD_PARTY_NOTICES.md`) |
