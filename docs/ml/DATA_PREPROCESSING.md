# Data Preprocessing: Code Cleaning, Parsing and Segmentation

| Field | Value |
|---|---|
| Document ID | ML-10 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | `apps/ml/app/pipeline/` (`detect.py`, `parse.py`, `segment.py`, `normalize.py`, `tokenize.py`) |
| Related | [DATASET_SPECIFICATION §5](DATASET_SPECIFICATION.md) (dataset-level cleaning, dedup, splits) · [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) · [CODEBERT_SPECIFICATION §3](CODEBERT_SPECIFICATION.md) · [INFERENCE_PIPELINE](INFERENCE_PIPELINE.md) · FR-ML-01 · FR-ANL-03 |

**Scope.** This document specifies preprocessing of **source code**, the part that runs identically at training time and in every request. Dataset-level steps (download, dedup, leakage removal, splits) are in [DATASET_SPECIFICATION §5](DATASET_SPECIFICATION.md).

---

## 1. Stages

```mermaid
flowchart LR
    A[Raw input<br/>bytes or str] --> B[Sanitize]
    B --> C[Detect language]
    C --> D[Parse<br/>tree-sitter]
    D --> E[Segment<br/>units]
    E --> F[Normalize<br/>for hashing]
    E --> G[Model text<br/>for CodeBERT]
    E --> H[UnitContext<br/>for features + rules]
```

| Stage | Input → output | Used by | p95 budget (typical snippet) |
|---|---|---|---|
| Sanitize | `str` → `CleanSource` | All | < 1 ms |
| Detect | `CleanSource` (+ hint) → `language, confidence` | All | 10 ms |
| Parse | source + language → `Tree` | All | 10 ms |
| Segment | `Tree` → `list[Unit]` | All | 10 ms |
| Normalize | `Unit` → `normalized_tokens`, `unit_hash` | Cache keys, dedup, fingerprints | 5 ms |
| Model text | `Unit` → cleaned text | CodeBERT | 2 ms |
| UnitContext | `Unit` + tree + rule hits → context | Features, rules | 2 ms |

---

## 2. Sanitize

| Rule | Action |
|---|---|
| Encoding | Input arrives as JSON strings (UTF-8). Uploaded/repo files are decoded as UTF-8 with `errors="replace"`; files with > 1% replacement characters are skipped as `BINARY_OR_ENCODING` |
| BOM | Strip a leading U+FEFF |
| Line endings | CRLF and CR → LF |
| NUL bytes | Reject the file (`PARSE_ERROR`, reason `NUL_BYTE`) |
| Tabs | Kept (affect columns only; columns are reported in characters) |
| Size | ≤ 2,000 lines and ≤ 200 KB per snippet; ≤ 64 units per batch (`PAYLOAD_TOO_LARGE`) |
| Line length | Lines > 2,000 characters (minified code) ⇒ file skipped on async paths (`MINIFIED`); snippets get `PARSE_ERROR` with a reason |

Sanitizing never changes code semantics; reported line numbers refer to the sanitized text, which has the same lines as the user's text.

---

## 3. Language Detection

| Step | Rule |
|---|---|
| 1 Hint | If the caller sends `language` ≠ `auto`, use it (no detection) |
| 2 Extension | For files: `.c .h` → c (`.h` re-checked for C++ syntax) · `.cc .cpp .cxx .hpp .hh` → cpp · `.py` → python · `.js .mjs .cjs` → javascript |
| 3 Candidates | Without hint/extension: candidates = all four languages, parsed under **one** shared 2 s budget (not 2 s each) |
| 4 Score | `score = 1 − byte_coverage`, where `byte_coverage` is the share of source bytes inside ERROR or MISSING nodes (a MISSING node counts as 1 byte). The node-count ratio `1 − error_nodes / total_nodes` was dropped: it barely separates the languages |
| 5 Decide | Best score ≥ 0.6 and ≥ 0.1 ahead of the second ⇒ that language, `confidence = score`. Best < 0.6 ⇒ `UNSUPPORTED_LANGUAGE` (lists supported languages) |
| 6 Tie-break | Only when the top candidates are within 0.1. C and C++ are resolved first: any C++-only node in the C++ tree that does not start at a C++ keyword the C tree reads as a plain name (`identifier` or `field_identifier`: `int new = 1;`, `return delete(p);`, `n->template`; keywords read as type names such as `class A {};` still count) (`class_specifier`, `template_declaration`, `namespace_definition`, `qualified_identifier`, `using_declaration`, `access_specifier`, `reference_declarator`, `lambda_expression`, `new_expression`, `catch_clause`, `nullptr`, …) ⇒ cpp, else c. Then the remaining candidates are compared by **marker hits**: node types and tokens counted in each candidate's own tree, outside ERROR, comment and string nodes (so `import` or `def` inside a C comment or string never counts). A unique maximum with at least one hit wins; equal hits fall back to the fewest ERROR/MISSING nodes; still equal ⇒ `LANGUAGE_AMBIGUOUS` with `candidates` |

Some snippets are valid in several languages with no distinguishing token (a bare `switch`, `new Foo().bar()`); they end as `LANGUAGE_AMBIGUOUS` or a valid reading, never a crash.

Target: ≥ 95% correct on the DS-5 detection set (AC-F02-3). The 206-snippet synthetic golden set in `apps/ml/tests/golden/detect/` checks the algorithm; it is not DS-5 and does not measure assumption A-11.

---

## 4. Parsing

| Rule | Detail |
|---|---|
| Grammars | Four pinned PyPI wheels on py-tree-sitter 0.27.0: `tree-sitter-c`, `tree-sitter-cpp`, `tree-sitter-python`, `tree-sitter-javascript` (exact versions in `uv.lock`). They install offline; nothing is downloaded at runtime (`tree-sitter-language-pack` was rejected: it fetches grammars on demand). `grammar_versions()` reads the installed versions; they go in the model-set manifest (`pipeline.grammars`) because they affect segmentation and features |
| Parser cache | One `Parser` per language per worker, created at startup |
| Timeout | py-tree-sitter 0.27 has no `timeout_micros`. The parse reads the source in chunks and passes `progress_callback`, which cancels once the deadline (2 s, injectable clock) has passed; exceeding ⇒ `PARSE_ERROR` (reason `TIMEOUT`). A cancelled parser is `reset()` before reuse |
| Error tolerance | Trees with error nodes are kept. If error nodes cover > 30% of the source ⇒ `PARSE_ERROR` with `details.line` = first error line |
| C preprocessor | Not expanded. `#define`/`#include` lines are kept; tree-sitter-c parses them as preprocessor nodes; macro invocations are treated as calls |

---

## 5. Segmentation (units)

A **unit** is the granularity of model scoring (FR-ML-01).

| Language | Units | Not units |
|---|---|---|
| C | `function_definition` | Prototypes, macros |
| C++ | `function_definition` (free functions, methods incl. in-class definitions, constructors, operators, lambdas assigned to a named variable) | Declarations, templates without bodies |
| Python | `function_definition` incl. methods and nested functions (each nested function is its own unit and is removed from its parent's text for scoring), decorated definitions (decorators included in range) | Lambdas, class bodies |
| JavaScript | `function_declaration`, `method_definition`, named `function_expression` / `arrow_function` assigned to a variable or property | Anonymous callbacks (they stay inside their parent unit) |
| All | **`<module>`** unit = top-level code outside any unit, only if it has ≥ 3 statements | — |

| Rule | Detail |
|---|---|
| Unit ID | `u_{start_line}-{end_line}` (snippets) or `{path}:u_{start}-{end}` (files); stable for identical input. Units on the same lines (for example two arrow functions on one line) get a suffix in source order: `u_{start}-{end}_2`, `_3`, … |
| Name | Identifier of the definition; methods as `Class.method`; anonymous assigned functions use the variable name |
| Minimum size | Units with < 2 statements are kept for rules but **not** model-scored (scores `null`, reason `TOO_SMALL`) |
| Limit | > 500 units in one snippet ⇒ only the 500 largest are model-scored; all get rules; response flag `units_truncated` |
| Overlap | Nested units: parent range still covers the child for display; parent model text excludes child bodies (replaced by a one-line stub) to avoid double scoring |

**C/C++ headers the grammar cannot read as a function (T-MLS-010).** Dataset functions often start with a macro or lack a return type. Two shapes become units:
- `MACRO(name) { ... }` (a test-framework or `DISAS_INSN(name)`-style macro): the grammar yields a function whose declarator is `(name)`; the unit name is the identifier inside the parentheses (`MACRO(name)(args)` is also named `name`).
- `name(args) { ... }` with no return type, or `macro_type(args) { ... }`: the grammar yields a call (or macro type) followed by a separate block at the top level. The pair is one unit when the call ends in a **missing** `;` (the parser had to invent it); `foo(1); { ... }` with a real `;` is not a unit. The unit spans the header and the block, is named after the callee (or the macro's first argument), and its statements are those of the block.

Still not segmented: a function whose body contains something the grammar cannot parse is read as an error tree whose header and block are loose top-level pieces; dataset rows like that fall back to the whole text (§8, flag `UNSEGMENTED`). Measured on Devign with `ml-research/data/prepare.py` (reports `data-2026.12.1` and `data-2026.12.2`).

---

## 6. Normalization (hashing only)

Used for `unit_hash`, cache keys, dataset dedup and fingerprints (ADR-0015). **Never** used as model input.

```
1. Take the unit's leaf tokens (tree-sitter), dropping comments
2. Map identifiers → "ID", string literals → "STR", numeric literals → "NUM", char literals → "CHR"
3. Keep keywords, operators and punctuation as-is
4. Join with single spaces → normalized string
5. unit_hash = sha256(language + "\n" + normalized string)
```

Property: renaming variables or reformatting does not change `unit_hash`; changing logic does.

---

## 7. Model Input Text (CodeBERT)

| Step | Rule |
|---|---|
| 1 | Unit source text (child units stubbed, §5) |
| 2 | Remove comments (comment node ranges) and docstrings (Python string expression as first statement) |
| 3 | Collapse each whitespace run to one space, keeping newlines as one space too (CodeXGLUE style) |
| 4 | Strip; if empty ⇒ unit not scored by CodeBERT (`EMPTY_AFTER_CLEANING`) |

Then tokenization and windowing per [CODEBERT_SPECIFICATION §3](CODEBERT_SPECIFICATION.md). Ablation E-11 in [MODEL_EVALUATION](MODEL_EVALUATION.md) checks the effect of removing comments.

---

## 8. Training-Time Use

| Dataset item | Treatment |
|---|---|
| Devign / Big-Vul `func` (one function per row) | Sanitize → parse with the dataset language → take the first `function_definition` as the unit; if none is found, wrap the whole text as one unit (`kind: function`) and flag `segmented=false` in the data report |
| Features, model text, `unit_hash` | Exactly the serving functions from `apps/ml/app/pipeline` (imported, not copied) |
| Rule-signal features | Fast rule pack of the **same rule-pack version** that the model set will ship with |

`ml-research/data/prepare.py` records the pipeline version (git commit of `apps/ml/app/pipeline`), grammar versions and rule-pack version in the data manifest; a model set may only ship with the same versions it was trained with ([MODEL_VERSIONING §5](MODEL_VERSIONING.md)).

---

## 9. Edge Cases

| Case | Behaviour |
|---|---|
| Empty snippet | 400 `VALIDATION_ERROR` (Gateway rejects first) |
| Only comments | No units; zero findings; risk 0 |
| Syntax errors in one function | That unit is scored if its subtree has ≤ 30% error nodes; otherwise rules only |
| Very long function (> 512 tokens) | Multiple windows ([CODEBERT_SPECIFICATION §3](CODEBERT_SPECIFICATION.md)) |
| Mixed languages in one file (e.g. SQL in strings) | Treated as the host language; strings are opaque |
| Generated/minified code | Skipped on async paths (`MINIFIED`) |
| `.h` with C++ syntax | Detected as cpp (§3) |

---

## 10. Tests and Commands

| Test | Command (from `apps/ml`) |
|---|---|
| Detection accuracy on DS-5 (≥ 95%) | `uv run pytest tests/golden -k detect` |
| Segmentation golden tests (units, names, ranges) per language | `uv run pytest tests/golden -k segment` |
| Normalization invariance (rename/reformat ⇒ same hash; logic change ⇒ different) | `uv run pytest tests/unit/pipeline/test_normalize.py` |
| Sanitizer cases (BOM, CRLF, NUL, minified) | `uv run pytest tests/unit/pipeline/test_sanitize.py` |
| Inspect units of a file | `uv run python -m app.pipeline.segment --file sample.py` |
