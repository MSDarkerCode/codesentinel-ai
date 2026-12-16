# Vector Database: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-08 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [EMBEDDING_STRATEGY](EMBEDDING_STRATEGY.md) · [RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md) · [DATABASE_SCHEMA](../architecture/DATABASE_SCHEMA.md) · [ADR-0030](../architecture/ADR/0030-knowledge-store-and-index-budget.md) |

---

## 1. Choice

**MongoDB Atlas Vector Search** (and **Atlas Search** for lexical/BM25 queries) on the existing Atlas cluster.

| Reason | Detail |
|---|---|
| No new provider | The system of record is already Atlas (C-TEC-01, [ADR-0005](../architecture/ADR/0005-mongodb-redis-persistence.md)) |
| Filters + vectors in one query | `$vectorSearch` pre-filters on metadata (language, kbVersion, owner) |
| Hybrid search | Atlas Search provides lexical scoring on the same collection |
| Free tier support | Vector Search works on Free clusters; the Free-cluster limits below shape the design |

---

## 2. Free-Tier Constraints (verify before relying on them)

| Constraint | Value as documented on 2026-12-16 | Design impact |
|---|---|---|
| Search + vector indexes on a Free cluster | **3 indexes total** (search or vector) | Exactly 3 indexes planned (§3) |
| Storage | Free clusters are small (≈ 0.5 GB class) | Vectors at 512–1024 dims; KB small; code units capped |
| Shared resources | Possible query latency contention | Retrieval p95 target 600 ms; cache query results |
| Upgrade | Raising the tier rebuilds indexes (initial sync) | Plan upgrades in a maintenance window |

---

## 3. Index Budget (3 on Free)

To fit, Phase 2's separate `unit_embeddings` and `corpus_units` collections are **merged** into one `code_units` collection with an `owner` field ([ADR-0030](../architecture/ADR/0030-knowledge-store-and-index-budget.md)).

| # | Index | Type | Collection | Purpose |
|---|---|---|---|---|
| 1 | `kb_vec` | vectorSearch | `knowledge_chunks` | Dense KB retrieval |
| 2 | `kb_text` | search (Atlas Search) | `knowledge_chunks` | Lexical KB retrieval (identifiers, CWE IDs, rule IDs) |
| 3 | `cu_vec` | vectorSearch | `code_units` | Similar-code search (corpus + user's own units) |

Regular MongoDB B-tree indexes (unique keys, filters) do **not** count toward this limit.

Migrations that need a temporary second vector index (embedding model change) require either a paid tier temporarily or dropping `cu_vec` during the migration window (similar-code search disabled).

---

## 4. Collections

### 4.1 `knowledge_chunks`

Schema in [CHUNKING_STRATEGY §4](CHUNKING_STRATEGY.md). Key fields: `_id` (stable ID), `kbVersion`, `kind`, `languages[]`, `cwe[]`, `ruleIds[]`, `categories[]`, `title`, `header`, `text`, `embedding` (float32 × 1024), `embModel`.

B-tree indexes: `{ kbVersion: 1, kind: 1 }`, `{ ruleIds: 1 }`, `{ cwe: 1 }`.

### 4.2 `code_units` (replaces `unit_embeddings` and `corpus_units`)

```ts
{
  _id: ObjectId,
  owner: string,              // "corpus" for the reference corpus, or the user's id
  scanId?: ObjectId,          // user units only
  unitHash: string,           // normalized-token hash (ADR-0015 normalization)
  language: "c" | "cpp" | "python" | "javascript",
  name: string, kind: "function" | "method" | "module",
  label?: "vulnerable" | "safe",           // corpus only
  cwe?: string[],                          // corpus only
  snippet?: string,                        // corpus only (≤ 4 KB, licence-permitted); never for user units
  embedding: BinData(vector, float32, 512),
  embModel: "voyage-code-4", embDims: 512,
  createdAt: Date
}
```

B-tree indexes: `{ owner: 1, unitHash: 1 }` unique; `{ owner: 1, scanId: 1 }` (cascade deletes).

---

## 5. Index Definitions

### 5.1 `kb_vec`

```json
{
  "name": "kb_vec",
  "type": "vectorSearch",
  "definition": {
    "fields": [
      { "type": "vector", "path": "embedding", "numDimensions": 1024, "similarity": "dotProduct", "quantization": "scalar" },
      { "type": "filter", "path": "kbVersion" },
      { "type": "filter", "path": "kind" },
      { "type": "filter", "path": "languages" },
      { "type": "filter", "path": "cwe" }
    ]
  }
}
```

### 5.2 `kb_text`

```json
{
  "name": "kb_text",
  "type": "search",
  "definition": {
    "mappings": {
      "dynamic": false,
      "fields": {
        "title":     { "type": "string", "analyzer": "lucene.english" },
        "header":    { "type": "string", "analyzer": "lucene.english" },
        "text":      { "type": "string", "analyzer": "lucene.english",
                       "multi": { "code": { "type": "string", "analyzer": "lucene.whitespace" } } },
        "cwe":       { "type": "token" },
        "ruleIds":   { "type": "token" },
        "languages": { "type": "token" },
        "kbVersion": { "type": "token" },
        "kind":      { "type": "token" }
      }
    }
  }
}
```

The `code` multi-analyzer keeps identifiers like `strcpy` or `snprintf` intact for exact matching.

### 5.3 `cu_vec`

```json
{
  "name": "cu_vec",
  "type": "vectorSearch",
  "definition": {
    "fields": [
      { "type": "vector", "path": "embedding", "numDimensions": 512, "similarity": "dotProduct", "quantization": "scalar" },
      { "type": "filter", "path": "owner" },
      { "type": "filter", "path": "language" },
      { "type": "filter", "path": "label" }
    ]
  }
}
```

Index options (`quantization`, analyzers) must be confirmed against the Atlas version in use at P6; scalar quantization reduces index memory roughly 4× with small recall loss, and is checked in the bake-off.

---

## 6. Query Templates

### 6.1 KB vector query

```js
[
  { $vectorSearch: {
      index: "kb_vec", path: "embedding", queryVector: qv,
      numCandidates: 150, limit: 20,
      filter: { kbVersion: activeKb, languages: { $in: [lang, "any"] } }
  } },
  { $project: { _id: 1, title: 1, header: 1, text: 1, source: 1, url: 1, cwe: 1, ruleIds: 1,
                score: { $meta: "vectorSearchScore" } } }
]
```

### 6.2 KB lexical query

```js
[
  { $search: {
      index: "kb_text",
      compound: {
        filter: [ { equals: { path: "kbVersion", value: activeKb } } ],
        should: [
          { text: { query: cweIds,  path: "cwe",     score: { boost: { value: 3 } } } },
          { text: { query: ruleIds, path: "ruleIds", score: { boost: { value: 4 } } } },
          { text: { query: keywords, path: ["title", "header", "text"] } },
          { text: { query: identifiers, path: { value: "text", multi: "code" }, score: { boost: { value: 2 } } } }
        ],
        minimumShouldMatch: 1
      }
  } },
  { $limit: 20 },
  { $project: { _id: 1, title: 1, header: 1, text: 1, score: { $meta: "searchScore" } } }
]
```

### 6.3 Similar-code query (user isolation is mandatory)

```js
{ $vectorSearch: {
    index: "cu_vec", path: "embedding", queryVector: qv, numCandidates: 200, limit: 10,
    filter: { $and: [ { language: lang }, { owner: { $in: ["corpus", userId] } } ] }
} }
```

A repository-layer helper builds this filter; calling `cu_vec` without the `owner` filter is rejected by a unit test and code review rule (NFR-PRIV-04, FR-SRCH-02).

Fusion of 6.1 and 6.2 happens in application code ([RETRIEVAL_STRATEGY §4](RETRIEVAL_STRATEGY.md)). A database-side rank-fusion stage may be evaluated if available on the cluster version.

---

## 7. Tuning Parameters

| Parameter | Start † | Tuning method |
|---|---|---|
| `numCandidates` (KB) | 150 (≈ 7.5 × limit) | Raise until recall@20 vs. exact search ≥ 0.98 on EV-RAG |
| `limit` (KB, per branch) | 20 | Fixed by fusion design |
| `numCandidates` (code) | 200 | Same method on EV-SIM |
| Quantization | scalar | Compare recall with/without at P6 |
| Dimensions | 1024 / 512 | Bake-off ([EMBEDDING_STRATEGY §6](EMBEDDING_STRATEGY.md)) |

---

## 8. Storage Estimate

| Collection | Docs | Vector bytes | Other bytes | Total (approx.) |
|---|---|---|---|---|
| `knowledge_chunks` | ~1,600 | 1,600 × 4 KB = 6.4 MB | ~3 MB text/metadata | ~10 MB |
| `code_units` (corpus) | ~20,000 | 20,000 × 2 KB = 40 MB | ~60 MB (snippets ≤ 4 KB) | ~100 MB |
| `code_units` (beta users) | ~12,000 | 24 MB | ~3 MB | ~27 MB |
| Vector index memory (scalar-quantized) | — | ≈ ¼ of raw vectors | — | ~18 MB |

Total ≈ 150 MB → fits the free cluster alongside the core data estimate (DATABASE_SCHEMA §9). If storage is tight, the corpus keeps vectors only and drops `snippet` text for non-displayed entries.

---

## 9. Operations

| Task | Procedure |
|---|---|
| Create indexes | Driver helper (`createSearchIndex`) in a migration script; wait for status `READY` before switching reads |
| Activate new KB version | Ingest with new `kbVersion` → validate → set `ACTIVE_KB_VERSION` config → keep previous version for rollback for 14 days → delete old chunks |
| Backups | Covered by the database backup plan; KB can be rebuilt from sources (deterministic ingest) |
| Monitoring | Query latency per index, result counts, empty-result rate ([AI_OBSERVABILITY](AI_OBSERVABILITY.md)) |
| Deletion | Account/scan deletion removes the user's `code_units` (cascade in the purge job, DATA_FLOW §9) |
| Fallback | If vector search is unavailable: lexical-only (KB); similar-code search returns `SEARCH_UNAVAILABLE`. FAISS fallback from [ADR-0018](../architecture/ADR/0018-vector-search.md) remains an option for the corpus only |
