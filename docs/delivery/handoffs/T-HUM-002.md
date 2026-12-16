## Handoff: T-HUM-002 Decide monthly budget ceiling (OQ-01) and AI spend cap
- **From:** HU-OWNER (recorded by Claude Code, session 2026-12-17) → **To:** HU-OWNER (requirement doc edits, AI task re-plan), DA-INFRA (T-INF-005), HU-OWNER (T-HUM-003)
- **Status:** done
- **Branch / PR:** owner/T-HUM-002

### What was done
- [D-010](../DECISIONS.md): ₹0/month, free tiers only, no card on any provider (a provider that requires a card is not allowed); AI spend cap USD 0, LLM features off, deterministic fallbacks; T-HUM-013 skipped.
- Updated figures: `docs/ai/AI_COST_OPTIMIZATION.md` §1 and §2 total, `docs/ai/AI_SYSTEM_DESIGN.md` (targets table), `docs/ai/LLM_SPECIFICATION.md` LR-3, `docs/delivery/PROGRESS.md` KPI row; removed the OQ-01 row from DECISIONS §5.

### Evidence
- Owner decision in session, 2026-12-17. `tools/dev/verify.sh quick` run before commit.

### Decisions made (and why)
- The AI cost model (§2, ≈ $5.35/month) is kept as a planning estimate in case the decision is revisited.

### Known issues / limitations
- Agents may not edit `docs/requirements/**`, `docs/architecture/**` or ADRs, so these still quote ₹1,000 or USD 8. Suggested text for the owner:

| File | Current | Suggested |
|---|---|---|
| `docs/requirements/OPEN_QUESTIONS.md` §1 table, OQ-01 row | status `Open` | `Decided → D-010` |
| `docs/requirements/OPEN_QUESTIONS.md` §4 decision log (new row) | — | `\| 2026-12-17 \| OQ-01 \| ₹0/month: free tiers only, no card on any provider; AI cap USD 0, LLM features off \| Self-funded; avoid any chance of charges \| — \| Manav Sharma \|` |
| `docs/requirements/CONSTRAINTS.md` C-BUD-01 | "₹0 … with a hard ceiling of ₹1,000 per month † … (Ceiling to be confirmed: OQ-01.)" | "Running cost is **₹0 per month** using free tiers only. No paid upgrades and no card saved on any provider; a provider that requires a card, even for a free tier, is not used (OQ-01, D-010)." |
| `docs/requirements/NON_FUNCTIONAL_REQUIREMENTS.md` NFR-AI-03 | "≤ USD 8 per month at beta load" | "USD 0 per month: LLM features disabled (D-010); per-request cost caps enforced if re-enabled" |
| `docs/requirements/PRD.md` line 156 | "≤ USD 8/month with hard cap" | "USD 0: LLM features off (D-010)" |
| `docs/requirements/ASSUMPTIONS.md` A-13 fallback | "Paid upgrade within C-BUD-01; reduce TTLs and stored data" | "Reduce TTLs, retention and quotas (no paid upgrade: D-010)" |
| `docs/architecture/SCALABILITY.md` §7 step 1 | "Upgrade to a paid tier (within C-BUD-01 …)" | "Paid tiers are excluded (D-010); reduce usage first, revisit OQ-01 only by owner decision" |
| `docs/architecture/ADR/0021-hosting-topology.md` Context | "within a ₹0–1,000/month budget" | "within a ₹0/month budget, on providers that need no card (D-010)" (amend when T-HUM-003 accepts it) |
| `docs/architecture/REDIS_DESIGN.md` line 219 | "Paid plan (~100 MB+) within C-BUD-01 … Money (owner decision T-HUM-002)" | "Paid plan: excluded by D-010" |

- The task graph still has T-HUM-013 upstream of 28 tasks (all DA-AI work, T-REL-002/003/004, T-HUM-014/015/016, T-SEC-003, T-OBS-002, T-QA-005, T-DOC-001, T-WEB-017/019). Re-planning is pending an owner answer.
- T-HUM-013 also covered the Atlas/Voyage embeddings key (semantic search, similar-code search), which is not an LLM feature.

### Next steps
1. Owner applies the doc edits above (or approves an agent task that names those files).
2. Owner decides how to re-plan the AI-dependent tasks; DA-LEAD updates `tools/delivery/tasks_data.py`.
3. T-INF-005 adds "no card required" to its host criteria.

### Watch out for
- Free container hosts that need no card may not meet the ML service's RAM needs; the spike must check this first.

### Proposed new tasks (out of scope here)
- Re-plan the task graph for D-010 (remove T-HUM-013 from release paths) · DA-LEAD
