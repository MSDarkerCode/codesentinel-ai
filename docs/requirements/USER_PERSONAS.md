# User Personas: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-03 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [USER_STORIES](USER_STORIES.md) · [USE_CASES](USE_CASES.md) · [ASSUMPTIONS](ASSUMPTIONS.md) |

> These personas are **hypotheses**, not research findings. They will be checked through beta interviews (see [ASSUMPTIONS](ASSUMPTIONS.md) A-01 to A-04).

---

## 1. Persona Summary

| ID | Name | Role | Primary goal | Priority |
|---|---|---|---|---|
| **P1** | Riya | Student developer | Learn from mistakes, get quick feedback | **Primary** |
| **P2** | Arjun | Professional developer | Catch risky code before a pull request is merged | **Primary** |
| **P3** | Meera | Tech lead / reviewer | See quality trends and hot spots across repos | Secondary |
| **P4** | Kabir | Recruiter / technical evaluator | Judge the project's depth in minutes | Secondary (demo audience) |
| **P5** | Admin | Platform operator (the owner) | Keep the platform healthy and fair to use | Internal |
| **AP1** | — | Enterprise security & compliance team | *Anti-persona*: needs certified SAST | Not served |
| **AP2** | — | Non-developer | *Anti-persona*: cannot act on code findings | Not served |

---

## 2. Primary Personas

### P1: Riya, Student Developer

| Attribute | Detail |
|---|---|
| Age / stage | 20, third-year B.Tech (CSE / ECE) |
| Experience | 1–2 years; C/C++ for DSA and systems courses, Python for ML, some JavaScript |
| Tools | VS Code, GitHub, online judges, ChatGPT-style assistants |
| Context | Works on assignments, hackathon projects and personal repos, often late at night, on a laptop |
| Tech comfort | High for coding; low for security concepts (buffer overflows, injection) |

**Goals**
- Get **fast feedback** on code before submitting it.
- **Understand** why something is risky, not just that it is.
- See **progress** over a semester.

**Pain points**
- Linter output is cryptic; CWE names mean nothing to her yet.
- She makes the same mistakes repeatedly and doesn't notice the pattern.
- She doesn't want to set up complex tools.

**Needs from CodeSentinel**
| Need | Feature |
|---|---|
| Zero setup | Google sign-in; paste and analyze |
| Plain-language reasons | Issue detail + explanations (FR-RES-04, FR-RES-05, FR-RES-06) |
| Learning loop | Recurring weaknesses + insights (FR-MEM-03, FR-MEM-04) |
| Progress | Risk trend over time (FR-HIST-03) |

**Quote:** *"Don't just tell me it's wrong. Tell me why, and remind me if I keep doing it."*

**Success for Riya:** after a month, her "unchecked buffer copy" count is trending down on the Insights page.

---

### P2: Arjun, Professional Developer

| Attribute | Detail |
|---|---|
| Age / stage | 27, backend engineer at a mid-size product company |
| Experience | 5 years; C++ services, Python tooling, Node.js APIs |
| Tools | GitHub PRs, CI, an existing linter |
| Context | Ships features weekly; reviews colleagues' PRs |
| Tech comfort | High |

**Goals**
- Catch risky code **before merge**, inside his existing GitHub workflow.
- Keep **noise low**; he will ignore a tool that cries wolf.
- Export findings into tools he already uses.

**Pain points**
- False positives waste review time.
- Switching to another web app for every PR is friction.
- ML tools that can't explain a result aren't trusted by his team.

**Needs from CodeSentinel**
| Need | Feature |
|---|---|
| Workflow integration | GitHub PR bot (FR-INT-01–04) |
| Low noise | Precision policy (FR-ML-08), false-positive suppression (FR-MEM-02) |
| Interoperability | SARIF export (FR-EXP-02) |
| Speed | Cache + p95 targets (FR-ANL-11, NFR-PERF-01) |
| Large inputs | Repo / ZIP scans with live progress (FR-ANL-06–10) |

**Quote:** *"If it flags something, I want the line, the reason and a confidence. And if I mark it as noise, never show it again."*

**Success for Arjun:** PR comments that his team actually acts on, with a false-positive rate he finds acceptable.

---

## 3. Secondary Personas

### P3: Meera, Tech Lead / Reviewer

| Attribute | Detail |
|---|---|
| Age / stage | 33, tech lead for a team of 6 |
| Context | Responsible for code quality and review standards across 3–4 repositories |

**Goals:** spot **hot spots** in repos; show the team **trends**; compare whether models agree before trusting them.

**Pain points:** no single picture of risk across a repo; one-off reports can't show improvement.

**Needs:** repo heatmap (FR-DASH-05), trends (FR-HIST-03), model comparison and agreement (FR-MOD-01–05), PDF report for meetings (FR-EXP-03), re-scan diff (FR-HIST-05).

**Quote:** *"Show me where the risk is concentrated and whether we're getting better."*

> Note: team workspaces are R3. In R1–R2, Meera uses her own account on repos she can access.

---

### P4: Kabir, Recruiter / Technical Evaluator

| Attribute | Detail |
|---|---|
| Role | Technical recruiter or interviewer reviewing a candidate's portfolio |
| Time available | 3–10 minutes |

**Goals:** see a **working demo instantly**, understand the **architecture** and judge **engineering depth**.

**Pain points:** sign-up walls, broken demos, unclear READMEs.

**Needs:** guest mode with example snippets (FR-GST-01–03), a landing page that explains the system, fast first result, visible model comparison and explanations.

**Quote:** *"Let me click one button and see it work."*

---

### P5: Admin / Platform Operator

| Attribute | Detail |
|---|---|
| Who | The project owner (Manav) |
| Context | Runs the platform on free or low-cost tiers |

**Goals:** keep services healthy; stop abuse; see model performance and queue state; recover failed jobs.

**Needs:** admin dashboard (FR-ADM-01), DLQ view + retry (FR-ADM-02), user disable and quotas (FR-ADM-03), model metrics (FR-ADM-04), observability (NFR-OBS-*).

---

## 4. Anti-Personas (explicitly not served)

| ID | Who | Why not served | Related scope item |
|---|---|---|---|
| **AP1** | Enterprise security / compliance team needing certified SAST, audit trails and SSO | Requires certifications, SAML and guarantees outside the project's scope | OOS-04, OOS-07, OOS-08 |
| **AP2** | Non-developers (managers wanting a single "safe / unsafe" stamp) | Findings need code literacy to act on; a single stamp would overstate certainty | OOS-13 |

---

## 5. Persona × Feature Matrix

| Feature area | P1 Riya | P2 Arjun | P3 Meera | P4 Kabir | P5 Admin |
|---|:-:|:-:|:-:|:-:|:-:|
| Snippet analysis | ●●● | ●● | ● | ●●● | — |
| Repo / ZIP scan | ● | ●●● | ●●● | ● | — |
| Explanations | ●●● | ●● | ●● | ●● | — |
| Model comparison | ● | ●● | ●●● | ●●● | ●● |
| History & trends | ●●● | ●● | ●●● | ● | — |
| Feedback & suppression | ●● | ●●● | ●● | — | — |
| Insights / weaknesses | ●●● | ● | ●● | ● | — |
| GitHub PR bot | — | ●●● | ●● | ● | — |
| Exports (SARIF / PDF) | — | ●●● | ●●● | — | — |
| Guest mode | ● | — | — | ●●● | — |
| Admin console | — | — | — | — | ●●● |

●●● critical · ●● important · ● nice to have · — not relevant

---

## 6. Key Scenarios per Persona

| Persona | Scenario | Use case |
|---|---|---|
| P1 | Pastes a C function before submitting an assignment | UC-02, UC-07 |
| P1 | Checks Insights at the end of the month | UC-08 |
| P2 | Opens a PR and reads the bot's summary comment | UC-05 |
| P2 | Marks a finding as a false positive | UC-09 |
| P2 | Exports SARIF for the team's tooling | UC-11 |
| P3 | Scans a repo and reviews the heatmap | UC-04 |
| P3 | Re-scans after a sprint to see what was fixed | UC-10 |
| P3 | Compares model outputs before trusting a finding | UC-06 |
| P4 | Runs a guest demo from the landing page | UC-15 |
| P5 | Retries failed jobs and checks model metrics | UC-14 |
