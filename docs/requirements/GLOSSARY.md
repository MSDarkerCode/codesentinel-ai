# Glossary: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-09 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |

Terms are grouped by domain and listed alphabetically within each group. When a term has a project-specific meaning, that meaning takes precedence over the general one.

---

## 1. Product Terms (project-specific)

| Term | Definition |
|---|---|
| **Agreement** | How many of the three models give the same label for a unit, shown as `3/3`, `2/3` or `1/3`. |
| **Analysis / Scan** | One run of the pipeline over a given input (snippet, upload, repo or PR). Stored as one scan record. Both words mean the same thing. |
| **Degraded mode** | Behaviour when the ML service is unavailable: only static-rule findings are returned and the scan is marked `degraded`. |
| **Ensemble** | The combined prediction made from the calibrated outputs of CodeBERT, XGBoost and Gradient Boosting. |
| **Finding / Issue** | A single flagged problem with a location, severity, category, confidence, source and message. Both words mean the same thing. |
| **Fingerprint** | A stable hash that identifies "the same issue" across scans. Used for diffs, suppression and weakness counts. |
| **Guest scan** | A rate-limited snippet scan by an unauthenticated visitor; nothing is persisted. |
| **Insight** | A card on the Insights page that turns a recurring weakness into a short explanation and tip. |
| **Job** | An asynchronous unit of work (upload, repo or PR scan) processed by a queue worker. |
| **Long-term memory** | User data kept indefinitely in MongoDB Atlas: profile, scans, issues, feedback, preferences, weaknesses, embeddings. |
| **Model outputs view** | Dashboard view that shows each model's probability, label, confidence, latency, agreement and ensemble verdict. |
| **Policy** | The ensemble threshold strategy chosen by the user: **Balanced** (max F1), **Precision** (fewer false alarms) or **Recall** (catch more). |
| **Recurring weakness** | An issue category that appears repeatedly in a user's scans over a time window (e.g. 30 days). |
| **Re-scan diff** | Comparison of a scan with its parent scan, classifying issues as **Fixed**, **New** or **Persisting**. |
| **Risk score** | A 0–100 number summarizing how risky a unit, file or scan is, based on ensemble probabilities and rule severities. |
| **Rule pack** | A named set of static-analysis rules that a user can enable or disable. |
| **Short-term memory** | Data kept in Redis with expiry (TTL): sessions, cache, recent scans, preference snapshot, suppression set, job progress. |
| **Source (of a finding)** | Where a finding came from: `rule`, `model` or `ensemble`. |
| **Suppression** | Hiding or down-ranking a finding whose fingerprint the user marked as a false positive. |
| **Unified dashboard** | The page that shows the three linked views (analysis results, model outputs, user history) with shared filters. |
| **Unit** | A function or method extracted from source code; the basic unit of ML analysis. |

---

## 2. Machine Learning Terms

| Term | Definition |
|---|---|
| **Accuracy** | Share of all predictions that are correct. Misleading on imbalanced data. |
| **Active learning** | Improving a model by adding new labelled examples chosen from real usage, here from user feedback. |
| **Calibration** | Adjusting a model's probabilities so that a predicted 0.8 really means about an 80% chance. |
| **Class imbalance** | When one label (e.g. "safe") is much more common than the other. |
| **CodeBERT** | A pretrained transformer for programming and natural languages (`microsoft/codebert-base`, about 125M parameters), fine-tuned here for vulnerability classification. |
| **Data leakage** | When information from the test set influences training, inflating metrics. |
| **Embedding** | A fixed-length numeric vector representing a code unit (768 numbers for CodeBERT). |
| **ECE (Expected Calibration Error)** | Average gap between predicted probability and observed frequency; lower is better. |
| **F1 score** | Harmonic mean of precision and recall. |
| **Feature engineering** | Turning code into numeric measurements (size, complexity, risky API counts) for tree models. |
| **Fine-tuning** | Further training a pretrained model on a specific task. |
| **Gradient Boosting** | An ensemble of decision trees trained one after another, each correcting the previous ones' errors. Here: scikit-learn's `GradientBoostingClassifier`. |
| **Integrated Gradients (IG)** | An attribution method that scores how much each input token contributed to a neural network's prediction. |
| **Isotonic regression** | A calibration method that fits a monotonic step function from raw scores to probabilities. |
| **Model card** | A short document describing a model's purpose, data, metrics, limits and version. |
| **ONNX** | Open Neural Network Exchange: a portable model format run here with ONNX Runtime. |
| **Precision** | Of the items flagged, the share that were really problematic. |
| **PR-AUC** | Area under the precision–recall curve; informative on imbalanced data. |
| **Quantization (INT8)** | Storing model weights as 8-bit integers to make CPU inference faster and smaller, usually with small accuracy loss. |
| **Recall** | Of the truly problematic items, the share that were flagged. |
| **ROC-AUC** | Area under the receiver operating characteristic curve; probability that a random positive is ranked above a random negative. |
| **SHAP** | SHapley Additive exPlanations: per-feature contributions to one prediction. |
| **Sliding window** | Splitting long input into overlapping chunks so each fits a model's token limit (512 for CodeBERT). |
| **Stacking** | Training a small model (e.g. logistic regression) on the outputs of other models to combine them. |
| **Temperature scaling** | A calibration method for neural networks that divides logits by a learned constant. |
| **Threshold** | Probability above which a unit is labelled risky. |
| **XGBoost** | A fast, regularized gradient-boosted tree library. |

---

## 3. Security & Code-Analysis Terms

| Term | Definition |
|---|---|
| **AST (Abstract Syntax Tree)** | A tree representation of code structure produced by a parser. |
| **Buffer overflow** | Writing past the end of a memory buffer; a common C/C++ vulnerability (e.g. CWE-120, CWE-787). |
| **CWE (Common Weakness Enumeration)** | A standard catalogue of software weakness types, each with an ID such as `CWE-89` (SQL injection). |
| **Cyclomatic complexity** | Number of independent paths through a function; higher means harder to test. |
| **False negative** | A real problem the tool missed. |
| **False positive** | A finding that is not actually a problem. |
| **Halstead metrics** | Size and effort metrics computed from operators and operands. |
| **OWASP** | Open Worldwide Application Security Project; publishes widely used security guidance such as the Top 10. |
| **SARIF** | Static Analysis Results Interchange Format (v2.1.0): standard JSON for analyzer results, accepted by GitHub code scanning and many IDEs. |
| **SAST** | Static Application Security Testing: analyzing source code without running it. |
| **Semgrep** | Open-source pattern-based static analysis tool used for rule findings. |
| **Bandit** | Open-source static analyzer for common Python security issues. |
| **Static analysis** | Examining code without executing it. |
| **tree-sitter** | An incremental parser generator that produces ASTs for many languages. |
| **Zip bomb** | A small archive that expands to a huge size to exhaust resources. |

---

## 4. Architecture & Platform Terms

| Term | Definition |
|---|---|
| **App Router** | Next.js routing system based on the `app/` directory, supporting React Server Components. |
| **BFF (Backend-for-Frontend)** | Server-side layer in the web app (Next.js route handlers) that calls backend services for the UI. |
| **BullMQ** | A Node.js job-queue library built on Redis. |
| **Cache-aside** | Pattern where the application checks the cache first and fills it after a miss. |
| **Circuit breaker** | A pattern that stops calling a failing service for a while to let it recover. |
| **Correlation ID / Request ID** | An ID attached to a request and passed between services so logs can be joined. |
| **DLQ (Dead-Letter Queue)** | Where jobs go after exhausting retries. |
| **Express** | Minimal Node.js web framework used for the gateway. |
| **FastAPI** | Python web framework used for the ML service; generates OpenAPI docs automatically. |
| **Gateway** | The Express service; the only public API. |
| **Idempotency key** | A client-supplied key that makes retrying a request safe (same result, no duplicate side effects). |
| **JWT (JSON Web Token)** | A signed token carrying claims (user, role, audience, expiry). |
| **MongoDB Atlas** | Managed MongoDB cloud service; also offers Atlas Vector Search. |
| **Monaco Editor** | The code editor component that powers VS Code, embedded in the web app. |
| **Next.js** | React framework used for the web app. |
| **OpenAPI** | Standard for describing REST APIs. |
| **OpenTelemetry (OTel)** | Vendor-neutral standard for traces, metrics and logs. |
| **Pub/Sub** | Publish/subscribe messaging; Redis channels carry job progress events. |
| **Rate limiting** | Restricting how many requests a user or IP can make in a time window. |
| **React Server Components (RSC)** | React components rendered on the server, reducing client JavaScript. |
| **Redis** | In-memory data store used for cache, sessions, queues and pub/sub. |
| **REST** | Resource-oriented HTTP API style; here with JSON bodies. |
| **SSE (Server-Sent Events)** | One-way server-to-browser event stream over HTTP, used for live job progress. |
| **TTL (Time To Live)** | How long a Redis key lives before it expires. |
| **Vector Search** | Finding the nearest embeddings to a query embedding. |

---

## 5. Auth Terms

| Term | Definition |
|---|---|
| **Better Auth** | Authentication library used in the Web service for Google sign-in, sessions, roles and Gateway JWTs ([ADR-0006](../architecture/ADR/0006-better-auth-and-gateway-jwt.md)). Replaces the earlier Auth.js (NextAuth) plan. |
| **JWKS** | JSON Web Key Set: the public keys the Gateway uses to verify JWTs issued by the Web service. |
| **Authorization Code flow** | OAuth 2.0 flow where the app exchanges a short-lived code for tokens on the server. |
| **ID token** | A JWT from Google (OpenID Connect) that identifies the signed-in user. |
| **Nonce** | A random value tied to a sign-in request to prevent replay of ID tokens. |
| **OAuth 2.0** | Standard for delegated authorization; used with OpenID Connect for sign-in. |
| **OIDC (OpenID Connect)** | Identity layer on top of OAuth 2.0. |
| **PKCE** | Proof Key for Code Exchange: protects the Authorization Code flow from code interception. |
| **RBAC** | Role-Based Access Control; roles here are `user` and `admin`. |
| **Scope** | Permission requested during OAuth; here only `openid email profile`. |
| **State parameter** | A random value used to prevent CSRF during the OAuth redirect. |

---

## 5a. AI Layer Terms (Phase 3)

| Term | Definition |
|---|---|
| **Agent** | An LLM in a loop that chooses tool calls within limits set by code ([AGENT_DESIGN](../ai/AGENT_DESIGN.md)). |
| **Abstention** | The model saying it lacks enough information instead of guessing. |
| **Context window** | The maximum tokens a model can read in one request. |
| **Deterministic fallback** | A non-AI answer built from rule metadata and knowledge-base text (FR-AI-11). |
| **Effort** | Anthropic API setting that trades thoroughness for speed and cost. |
| **Faithfulness** | Share of an answer's claims that are supported by its sources. |
| **Grounding** | Basing an answer on provided sources rather than model memory. |
| **Hybrid search** | Combining vector (semantic) and lexical (keyword) search. |
| **Knowledge base (KB)** | Curated passages (rule docs, CWE, guidance, fix examples) used for retrieval. |
| **LLM-as-judge** | Using a (stronger) model with a rubric to grade outputs in evaluations. |
| **Prompt caching** | Reusing a processed prompt prefix across calls at a reduced price. |
| **Prompt injection** | Text in data (e.g. a code comment) that tries to make the model follow new instructions. |
| **RAG** | Retrieval-augmented generation: retrieve relevant passages, then generate an answer from them. |
| **Reranker** | A model that reorders retrieved candidates by relevance to the query. |
| **RRF** | Reciprocal Rank Fusion: merges ranked lists by summing 1/(k + rank). |
| **Structured output** | Model output constrained to a JSON schema. |
| **Token** | The unit models read and bill by (roughly 3–4 characters of English or code). |
| **Tool** | A function the model can request; executed by our code with validation. |
| **Verification (fix)** | Re-analysing a patched unit with CodeSentinel's detectors before showing it ([ADR-0031](../architecture/ADR/0031-verify-fixes-before-display.md)). |

## 6. Process Terms

| Term | Definition |
|---|---|
| **Acceptance criteria** | Conditions a user story must meet to be accepted, written as Given / When / Then. |
| **Anti-persona** | A user type the product deliberately does not serve. |
| **Epic** | A group of related user stories. |
| **MoSCoW** | Prioritization: Must, Should, Could, Won't. |
| **MVP** | Minimum Viable Product: release R1. |
| **Persona** | A fictional but realistic user used to guide design decisions. |
| **Release (R1–R3)** | R1 MVP, R2 Advanced, R3 Stretch (see [SCOPE](SCOPE.md)). |
| **SMART** | Specific, Measurable, Achievable, Relevant, Time-bound. |
