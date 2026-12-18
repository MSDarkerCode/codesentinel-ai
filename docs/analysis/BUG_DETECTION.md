# Bug Detection Methodology

| Field | Value |
|---|---|
| Document ID | CA-06 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Related | [CODE_ANALYSIS_SPECIFICATION §3](CODE_ANALYSIS_SPECIFICATION.md) · [STATIC_ANALYSIS_DESIGN](STATIC_ANALYSIS_DESIGN.md) · [VULNERABILITY_DETECTION](VULNERABILITY_DETECTION.md) |

---

## 1. Scope

A **bug** here is a defect that makes code behave wrongly, leak resources or crash, without being primarily a security weakness. Bugs are findings of kind `bug` in categories `resource-management`, `error-handling`, `correctness` and `concurrency`.

| Detector | Role for bugs |
|---|---|
| Fast rules | **Primary**: specific, line-level bug patterns (§2) |
| ML ensemble | **Secondary**: the models were trained on vulnerability labels, not general bug labels, so their `defect-risk` findings are a broad "this function looks risky" signal, not a bug detector. The UI says so in the model card |
| Deep tier (Bandit/Semgrep) | Adds bug-pattern rules on async scans after licence approval |

Honest limit: without a bug-labelled dataset, model quality for general bugs is **not measured**; only rule precision is.

---

## 2. R1 Bug Rule Set

Pack `2026.12` ships the rules that are not struck through; struck-through rules are deferred to T-RUL-003. `js.parseint-no-radix` (low, correctness) was added to the JavaScript set. The pack files are authoritative for severities.

### 2.1 C / C++

| Rule ID | Pattern | Category | CWE | Severity |
|---|---|---|---|---|
| `c.unchecked-return` | Discarded result of must-check APIs (`read`, `write`, `fread`, `fopen`, `snprintf`, `recv`) | error-handling | 252 | medium |
| ~~`c.fopen-no-fclose`~~ (T-RUL-003) | `fopen` in a unit with no `fclose` on that handle and the handle not returned | resource-management | 404 / 775 | medium |
| ~~`c.malloc-no-free`~~ (T-RUL-003) | Local allocation never freed, returned or stored | resource-management | 401 | low |
| `c.assign-in-condition` | `if (x = y)` (single `=` in a condition, not parenthesized) | correctness | 481 | medium |
| `c.switch-no-break` | Non-empty `case` falling through without a comment or `[[fallthrough]]` | correctness | 484 | low |
| `c.unreachable-code` | Statements after `return`/`break`/`goto` in the same block | correctness | 561 | low |
| ~~`c.uninitialized-local`~~ (T-RUL-003) | Local variable read before any assignment on the straight-line path | correctness | 457 | medium |
| ~~`c.int-overflow-alloc`~~ (T-RUL-003) | `malloc(a * b)` without an overflow check | correctness | 190 / 680 | medium |
| ~~`c.toctou-access`~~ (T-RUL-003) | `access()` followed by `open()` on the same path | concurrency | 367 | medium |

### 2.2 Python

| Rule ID | Pattern | Category | CWE | Severity |
|---|---|---|---|---|
| `py.mutable-default-arg` | `def f(x=[])` / `{}` / `set()` | correctness | — | medium |
| `py.bare-except` | `except:` or `except BaseException:` | error-handling | 396 | low |
| `py.except-pass` | `except …: pass` (silent swallow) | error-handling | 390 | low |
| `py.open-no-context` | `open()` not in `with` and not closed in the unit | resource-management | 775 | low |
| `py.is-literal-compare` | `x is "str"` / `x is 1` | correctness | 597 | medium |
| `py.unreachable-code` | Statements after `return`/`raise` | correctness | 561 | low |
| ~~`py.shadowed-builtin`~~ (T-RUL-003) | Assigning to `list`, `dict`, `id`, `type`, `input` | correctness | — | low |

### 2.3 JavaScript

| Rule ID | Pattern | Category | CWE | Severity |
|---|---|---|---|---|
| `js.loose-equality-null` | `== null`-style mixed with `==` on other values in one condition | correctness | 597 | low |
| `js.unhandled-promise` | Call to an `async` function / `.then` chain without `await`, `.catch` or `return` in the unit | error-handling | 252 | medium |
| `js.empty-catch` | `catch (e) {}` | error-handling | 390 | low |
| `js.assign-in-condition` | `if (a = b)` | correctness | 481 | medium |
| `js.unreachable-code` | Statements after `return`/`throw` | correctness | 561 | low |
| `js.array-delete` | `delete arr[i]` (leaves holes) | correctness | — | low |
| `js.parseint-no-radix` | `parseInt(x)` without radix | correctness | — | low |

---

## 3. Bug vs Security Boundary

| Case | Classified as |
|---|---|
| Unchecked `malloc` leading to NULL dereference | Security (`memory-safety`, CWE-690) because NULL dereference can crash a service; listed in [VULNERABILITY_DETECTION](VULNERABILITY_DETECTION.md) |
| Leaked file handle | Bug (`resource-management`) |
| Integer overflow in an allocation size | Bug (`correctness`) by default; becomes security when the size comes from function parameters (rule raises severity to high and category to `memory-safety`) |
| Empty exception handler | Bug (`error-handling`) |

---

## 4. Evaluation

| Check | Target |
|---|---|
| Fixtures per rule | 100% positive fire, 0 negative fire |
| Known-good suite | ≤ 1 hit per rule |
| Beta verdicts | Rules over 50% false-positive (≥ 10 verdicts) reviewed ([FALSE_POSITIVE_HANDLING §5](FALSE_POSITIVE_HANDLING.md)) |

Commands: [STATIC_ANALYSIS_DESIGN §8](STATIC_ANALYSIS_DESIGN.md).
