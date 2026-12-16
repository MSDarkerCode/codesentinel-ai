# Chunking Strategy: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-09 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [RAG_ARCHITECTURE](RAG_ARCHITECTURE.md) · [EMBEDDING_STRATEGY](EMBEDDING_STRATEGY.md) · [VECTOR_DATABASE](VECTOR_DATABASE.md) |

---

## 1. Goals

| Goal | Why |
|---|---|
| A chunk answers **one** question well | Higher retrieval precision; citations point to something specific |
| A chunk makes sense **on its own** | It is read without its neighbours |
| Code is never split mid-construct | Broken code misleads both embeddings and the LLM |
| Stable IDs across re-ingestion | Citations and caches survive |
| Small enough to pack 5–8 into a prompt | Budget ≈ 2,500 tokens for passages ([MODEL_CONFIG §4](MODEL_CONFIG.md)) |

---

## 2. Strategy by Content Type

The rule is **structure-aware splitting**: split on the document's own structure first (sections, rules, function boundaries), and fall back to size-based splitting only when a structural unit is too big.

| Content | Split unit | Target size | Max | Overlap | Notes |
|---|---|---|---|---|---|
| **Rule docs** (KS-1) | One chunk per section: *Overview*, *Why it matters*, *Safe patterns*, *False positives* | 150–400 tokens | 600 | none | Overview chunk always includes rule ID, CWE, languages |
| **CWE entries** (KS-2) | One chunk per CWE section: *Description*, *Extended description*, *Common consequences*, *Potential mitigations*, *Demonstrative example N* | 200–500 | 800 | none (sections are self-contained) | Long mitigation lists split per phase (design / implementation) |
| **OWASP sheets** (KS-3) | Heading hierarchy (H2/H3); recursive split by paragraph if over max | 300–500 | 800 | 50 tokens (paragraph split only) | Code blocks kept whole with their preceding paragraph |
| **Fix example pairs** (KS-4) | One chunk = vulnerable unit + fixed unit + 1–3 sentence explanation | 200–700 | 1,200 (exception) | none | **Never split**; if larger than max, the pair is excluded |
| **Safe-API notes** (KS-5) | One note per chunk | 100–300 | 500 | none | |
| **Product help** (KS-6) | Heading sections | 150–400 | 600 | none | Filtered to `kind=product_help` |
| **User code units** (`code_units`) | Function/method from tree-sitter (same as detection) | — | 2,000 | — | Longer units: embed the first 2,000 tokens plus a signature header; not used as LLM context directly |

Token counts use the Voyage tokenizer at ingest (reported by the embedding API) and are cross-checked against Claude token counting for prompt budgets.

---

## 3. Contextual Headers

Each chunk's embedded text is prefixed with a short header so it stays meaningful alone. This is the "contextual chunk" idea, done cheaply with metadata instead of an LLM call per chunk.

```text
[CWE-120 Buffer Copy without Checking Size of Input › Potential Mitigations › Implementation]
Languages: C, C++
<chunk text…>
```

For fix examples:

```text
[Fix example › CWE-120 › C › replace unbounded strcpy with length check]
Vulnerable:
<code>
Fixed:
<code>
Why: <1–3 sentences>
```

The header is part of the **embedded** text and of the **displayed** passage title, but stored separately (`header`, `text`) so it can be re-rendered.

---

## 4. Chunk Schema

```ts
interface KnowledgeChunk {
  _id: string;                 // stable id, e.g. "kb:cwe-120#mitigations:implementation"
  kbVersion: string;           // "kb-2027.01.1"
  kind: "rule_doc" | "cwe" | "guidance" | "fix_example" | "api_note" | "product_help";
  source: string;              // "CodeSentinel" | "MITRE CWE" | "OWASP Cheat Sheet Series" | …
  url?: string;                // canonical source URL (allow-listed domains only)
  license: string;             // e.g. "own", "CWE ToU", "CC BY-SA 4.0"
  attribution?: string;
  title: string;               // display title
  header: string;              // contextual header
  text: string;                // chunk body (markdown, code fenced)
  cwe: string[];               // ["CWE-120", "CWE-787"]
  ruleIds: string[];           // ["c.unsafe-strcpy"]
  languages: string[];         // ["c","cpp"] or ["any"]
  categories: string[];        // ["memory-safety"]
  tokens: number;
  contentHash: string;         // sha256(header + text)
  embModel: string;            // "voyage-4"
  embedding: number[];         // stored as BSON float32 vector (1024)
  createdAt: Date;
}
```

### 4.1 ID rules

- `kb:rule:<ruleId>#<section>` for rule docs
- `kb:cwe-<n>#<section>[:<subsection>]` for CWE
- `kb:owasp:<sheet-slug>#<heading-slug>` for OWASP
- `kb:fix:<cwe>:<lang>:<shortHash>` for fix pairs
- IDs depend on **structure**, not content; content changes update `contentHash` and the vector, not the ID.

---

## 5. Splitting Algorithm (documents)

```python
def chunk_document(doc, max_tokens=800, target=450, overlap=50):
    for section in split_by_headings(doc, levels=[2, 3]):      # structure first
        header = build_header(doc, section)
        if tokens(header + section.text) <= max_tokens:
            yield make_chunk(header, section.text)
            continue
        # too big: split by paragraphs, keep code blocks attached to the preceding paragraph
        blocks = merge_code_with_previous(split_paragraphs(section.text))
        for window in pack(blocks, target=target, max=max_tokens, overlap_tokens=overlap):
            yield make_chunk(header + f" (part {window.index})", window.text)
```

- `pack` never splits inside a fenced code block; a single block over `max_tokens` is truncated with a "(truncated)" marker and flagged in the ingest report.
- Very short sections (< 60 tokens) are merged with the next sibling under the same parent heading.

---

## 6. Deduplication

| Level | Method | Action |
|---|---|---|
| Exact | `contentHash` | Keep one; record all sources |
| Near-duplicate | MinHash (5-gram shingles), Jaccard ≥ 0.85 | Keep the higher-priority source (own rule docs > CWE > OWASP > examples) |
| Fix pairs | Normalized-token hash of the vulnerable unit (same as [ADR-0011](../architecture/ADR/0011-datasets-and-splits.md)) | Drop duplicates; **exclude pairs whose functions appear in the ML test split** to avoid leaking evaluation data |

---

## 7. Validation and Tuning

- Ingest report: chunk count per source and kind, token histogram, oversize/truncated chunks, dedupe stats.
- Retrieval ablation on EV-RAG at P6: target size 300 vs. 450 vs. 650 tokens; headers on vs. off. Expected outcome: headers on, target ~450; the result is recorded here.
- Any change to chunking bumps `kbVersion` and re-runs EV-RAG and EV-EXPLAIN before activation.
