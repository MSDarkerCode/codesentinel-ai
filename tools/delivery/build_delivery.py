#!/usr/bin/env python3
"""Validate the task dataset and regenerate delivery docs.

Usage: python3 tools/delivery/build_delivery.py [--check]
  --check  validate only (non-zero exit on errors); used in CI.
"""
import json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from tasks_data import T, SPRINTS, MILESTONES, AGENTS, WORKSTREAMS, EPICS  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCS = os.path.join(ROOT, "docs", "delivery")
HOURS = {"S": 2, "M": 4, "L": 8, "XL": 16}
REVIEW = {"S": 0.25, "M": 0.5, "L": 1.0, "XL": 2.0}
OWNER_CAPACITY = 20.0          # hours/week (A-21)
SPRINT_ORDER = list(SPRINTS)
BY_ID = {t["id"]: t for t in T}
STATUS_ICON = {"todo": "⬜", "in_progress": "🟦", "review": "🟨", "blocked": "🟥", "done": "✅"}

def hours(t):
    s = t["size"]
    return float(s[1:]) if s.startswith("H") else float(HOURS[s])

def review_hours(t):
    return 0.0 if t["size"].startswith("H") or t["status"] == "done" else REVIEW[t["size"]]

def sidx(s): return SPRINT_ORDER.index(s)

# ───────────── validation ─────────────
def validate():
    errs, warns = [], []
    ids = [t["id"] for t in T]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup: errs.append(f"Duplicate ids: {sorted(dup)}")
    for t in T:
        if not re.fullmatch(r"T-[A-Z]+-\d{3}", t["id"]): errs.append(f"Bad id {t['id']}")
        if t["ws"] not in WORKSTREAMS: errs.append(f"{t['id']}: unknown workstream {t['ws']}")
        if t["agent"] not in AGENTS: errs.append(f"{t['id']}: unknown agent {t['agent']}")
        if t["sprint"] not in SPRINTS: errs.append(f"{t['id']}: unknown sprint {t['sprint']}")
        if not (t["size"] in HOURS or re.fullmatch(r"H\d+(\.\d+)?", t["size"])): errs.append(f"{t['id']}: bad size {t['size']}")
        if (t["agent"] == "HU-OWNER") != t["size"].startswith("H"): errs.append(f"{t['id']}: human tasks use H<n> sizes, agents use S/M/L/XL")
        if t["status"] not in STATUS_ICON: errs.append(f"{t['id']}: bad status")
        for d in t["deps"]:
            if d not in BY_ID: errs.append(f"{t['id']}: unknown dependency {d}"); continue
            if sidx(BY_ID[d]["sprint"]) > sidx(t["sprint"]):
                errs.append(f"{t['id']} ({t['sprint']}) depends on later task {d} ({BY_ID[d]['sprint']})")
        if t["status"] == "done" and any(BY_ID[d]["status"] != "done" for d in t["deps"] if d in BY_ID):
            errs.append(f"{t['id']} is done but a dependency is not")
    # cycles
    state = {}
    def dfs(n, stack):
        state[n] = 1
        for d in BY_ID[n]["deps"]:
            if d not in BY_ID: continue
            if state.get(d) == 1: errs.append(f"Cycle: {' → '.join(stack + [d])}")
            elif state.get(d) is None: dfs(d, stack + [d])
        state[n] = 2
    for i in BY_ID:
        if i not in state: dfs(i, [i])
    # epics: every task in exactly one epic
    seen = defaultdict(list)
    for e, (_, _, ids_) in EPICS.items():
        for i in ids_:
            seen[i].append(e)
            if i not in BY_ID: errs.append(f"{e}: unknown task {i}")
    for t in T:
        if len(seen.get(t["id"], [])) != 1: errs.append(f"{t['id']}: in epics {seen.get(t['id'], [])}")
    # capacity
    for s in SPRINT_ORDER:
        own = sum(hours(t) for t in T if t["sprint"] == s and t["agent"] == "HU-OWNER") + \
              sum(review_hours(t) for t in T if t["sprint"] == s)
        if own > OWNER_CAPACITY: warns.append(f"{s}: owner load {own:.1f} h > {OWNER_CAPACITY} h")
    return errs, warns

# ───────────── analysis ─────────────
def critical_path():
    memo = {}
    def longest(n):
        if n in memo: return memo[n]
        best = (0.0, [])
        for d in BY_ID[n]["deps"]:
            c = longest(d)
            if c[0] > best[0]: best = c
        memo[n] = (best[0] + hours(BY_ID[n]), best[1] + [n])
        return memo[n]
    todo = [t["id"] for t in T if t["status"] != "done"]
    return max((longest(i) for i in todo), key=lambda x: x[0])

def blocks_map():
    m = defaultdict(list)
    for t in T:
        for d in t["deps"]: m[d].append(t["id"])
    return m

def ready_queue():
    return [t for t in T if t["status"] == "todo" and all(BY_ID[d]["status"] == "done" for d in t["deps"])]

# ───────────── rendering helpers ─────────────
def esc(s): return s.replace("|", "\\|")
def refs(t): return ", ".join(t["refs"]) if t["refs"] else "—"
def deps(t): return ", ".join(t["deps"]) if t["deps"] else "—"

def inventory():
    out = []
    counts = defaultdict(int)
    for t in T: counts[t["status"]] += 1
    agent_h = sum(hours(t) for t in T if t["agent"] != "HU-OWNER")
    human_h = sum(hours(t) for t in T if t["agent"] == "HU-OWNER")
    out.append(f"**{len(T)} tasks** · agent effort ≈ **{agent_h:.0f} h** · owner tasks ≈ **{human_h:.0f} h** · "
               + " · ".join(f"{STATUS_ICON[k]} {k}: {v}" for k, v in counts.items()) + "\n")
    for ws, name in WORKSTREAMS.items():
        rows = [t for t in T if t["ws"] == ws]
        if not rows: continue
        out.append(f"\n### {ws}: {name} ({len(rows)})\n")
        out.append("| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |")
        out.append("|---|---|---|---|---|---|---|---|")
        for t in rows:
            out.append(f"| {t['id']} | {esc(t['title'])} | {t['agent']} | {t['sprint']} | {t['size']} | {deps(t)} | {esc(refs(t))} | {STATUS_ICON[t['status']]} |")
    return "\n".join(out)

def sprints_md():
    out = []
    for s, (a, b, goal, ms) in SPRINTS.items():
        rows = [t for t in T if t["sprint"] == s]
        agent_h = defaultdict(float)
        for t in rows: agent_h[t["agent"]] += hours(t)
        own = sum(hours(t) for t in rows if t["agent"] == "HU-OWNER") + sum(review_hours(t) for t in rows)
        out.append(f"\n### {s} · {a} → {b}\n")
        out.append(f"**Goal:** {goal}" + (f"  \n**Milestone:** {ms}: {MILESTONES[ms]}" if ms else ""))
        out.append("\n| ID | Task | Agent | Size | Depends on | Status |\n|---|---|---|---|---|---|")
        for t in sorted(rows, key=lambda x: (x["agent"], x["id"])):
            out.append(f"| {t['id']} | {esc(t['title'])} | {t['agent']} | {t['size']} | {deps(t)} | {STATUS_ICON[t['status']]} |")
        load = " · ".join(f"{k} {v:.0f} h" for k, v in sorted(agent_h.items()))
        out.append(f"\n*Load:* {load} · **owner time (own tasks + reviews) ≈ {own:.1f} h / {OWNER_CAPACITY:.0f} h**")
    return "\n".join(out)

def workload_matrix():
    head = "| Agent | " + " | ".join(SPRINT_ORDER) + " | Total |"
    out = [head, "|---|" + "---|" * (len(SPRINT_ORDER) + 1)]
    for ag in AGENTS:
        vals = [sum(hours(t) for t in T if t["agent"] == ag and t["sprint"] == s) for s in SPRINT_ORDER]
        if not any(vals): continue
        out.append(f"| {ag} | " + " | ".join(f"{v:.0f}" if v else "·" for v in vals) + f" | **{sum(vals):.0f}** |")
    own = [sum(hours(t) for t in T if t["sprint"] == s and t["agent"] == "HU-OWNER") + sum(review_hours(t) for t in T if t["sprint"] == s) for s in SPRINT_ORDER]
    out.append("| *Owner incl. reviews* | " + " | ".join(f"*{v:.1f}*" for v in own) + f" | *{sum(own):.0f}* |")
    return "\n".join(out)

def per_agent_lists():
    out = []
    for ag, name in AGENTS.items():
        rows = [t for t in T if t["agent"] == ag]
        if not rows: continue
        out.append(f"\n### {ag}: {name} ({len(rows)} tasks, {sum(hours(t) for t in rows):.0f} h)\n")
        out.append("| Sprint | ID | Task | Size | Status |\n|---|---|---|---|---|")
        for t in sorted(rows, key=lambda x: (sidx(x["sprint"]), x["id"])):
            out.append(f"| {t['sprint']} | {t['id']} | {esc(t['title'])} | {t['size']} | {STATUS_ICON[t['status']]} |")
    return "\n".join(out)

def dep_table():
    bm = blocks_map()
    out = ["| Task | Sprint | Depends on | Blocks |", "|---|---|---|---|"]
    for t in T:
        out.append(f"| {t['id']} | {t['sprint']} | {deps(t)} | {', '.join(bm.get(t['id'], [])) or '—'} |")
    return "\n".join(out)

def crit_md():
    total, path = critical_path()
    out = [f"Longest dependency chain among open tasks: **{len(path)} tasks, ≈ {total:.0f} effort-hours** "
           f"(sequential, assuming unlimited parallelism elsewhere).\n",
           "| # | Task | Sprint | Agent | Hours |", "|---|---|---|---|---|"]
    for i, n in enumerate(path, 1):
        t = BY_ID[n]; out.append(f"| {i} | {n}: {esc(t['title'])} | {t['sprint']} | {t['agent']} | {hours(t):.0f} |")
    out.append("\n```mermaid\nflowchart LR")
    for a, b in zip(path, path[1:]): out.append(f"    {a.replace('-', '_')}[\"{a}\"] --> {b.replace('-', '_')}[\"{b}\"]")
    out.append("```")
    return "\n".join(out)

def sprint_graphs():
    out = []
    for s in SPRINT_ORDER[1:]:
        rows = [t for t in T if t["sprint"] == s]
        ids = {t["id"] for t in rows}
        out.append(f"\n#### {s}\n\n```mermaid\nflowchart LR")
        ext = set()
        for t in rows:
            n = t["id"].replace("-", "_")
            out.append(f"    {n}[\"{t['id']}<br/>{t['agent']}\"]")
            for d in t["deps"]:
                if d in ids: out.append(f"    {d.replace('-', '_')} --> {n}")
                else: ext.add(d)
        if ext:
            out.append(f"    subgraph prev[\"From earlier sprints\"]")
            for d in sorted(ext): out.append(f"        {d.replace('-', '_')}[\"{d}\"]")
            out.append("    end")
            for t in rows:
                for d in t["deps"]:
                    if d not in ids: out.append(f"    {d.replace('-', '_')} -.-> {t['id'].replace('-', '_')}")
        out.append("```")
    return "\n".join(out)

def milestone_graph():
    out = ["```mermaid", "flowchart LR"]
    ms = [(s, v[3]) for s, v in SPRINTS.items() if v[3]]
    for (s1, m1), (s2, m2) in zip(ms, ms[1:]):
        out.append(f"    {m1}[\"{m1} · {s1}<br/>{MILESTONES[m1][:48]}…\"] --> {m2}[\"{m2} · {s2}<br/>{MILESTONES[m2][:48]}…\"]")
    out.append("```")
    return "\n".join(out)

def progress_md():
    total_h = sum(hours(t) for t in T)
    done_h = sum(hours(t) for t in T if t["status"] == "done")
    out = [f"**Overall:** {sum(t['status']=='done' for t in T)}/{len(T)} tasks done · "
           f"{done_h:.0f}/{total_h:.0f} effort-hours ({100*done_h/total_h:.0f}%)\n",
           "| Sprint | Dates | Tasks | Done | In progress | Blocked | Effort done | Milestone |",
           "|---|---|---|---|---|---|---|---|"]
    for s, (a, b, _, ms) in SPRINTS.items():
        rows = [t for t in T if t["sprint"] == s]
        th = sum(hours(t) for t in rows); dh = sum(hours(t) for t in rows if t["status"] == "done")
        pct = f"{100*dh/th:.0f}%" if th else "—"
        out.append(f"| {s} | {a} → {b} | {len(rows)} | {sum(t['status']=='done' for t in rows)} | "
                   f"{sum(t['status'] in ('in_progress','review') for t in rows)} | {sum(t['status']=='blocked' for t in rows)} | {pct} | {ms or '—'} |")
    out.append("\n| Workstream | Tasks | Done | % effort |\n|---|---|---|---|")
    for ws, name in WORKSTREAMS.items():
        rows = [t for t in T if t["ws"] == ws]
        if not rows: continue
        th = sum(hours(t) for t in rows); dh = sum(hours(t) for t in rows if t["status"] == "done")
        out.append(f"| {ws} {name} | {len(rows)} | {sum(t['status']=='done' for t in rows)} | {100*dh/th:.0f}% |")
    rq = ready_queue()
    out.append(f"\n**Ready to start now ({len(rq)}):** all dependencies done\n")
    out.append("| ID | Task | Agent | Sprint |\n|---|---|---|---|")
    for t in rq: out.append(f"| {t['id']} | {esc(t['title'])} | {t['agent']} | {t['sprint']} |")
    return "\n".join(out)

def epics_md():
    out = ["| Epic | Name | Tasks | Effort (h) | Done | Sprints |", "|---|---|---|---|---|---|"]
    for e, (name, goal, ids_) in EPICS.items():
        rows = [BY_ID[i] for i in ids_]
        sp = sorted({t["sprint"] for t in rows}, key=sidx)
        out.append(f"| {e} | {name} | {len(rows)} | {sum(hours(t) for t in rows):.0f} | {sum(t['status']=='done' for t in rows)} | {sp[0]}–{sp[-1]} |")
    for e, (name, goal, ids_) in EPICS.items():
        out.append(f"\n### {e}: {name}\n\n*Goal:* {goal}\n")
        out.append("| Task | Title | Agent | Sprint | Size |\n|---|---|---|---|---|")
        for i in sorted(ids_, key=lambda x: (sidx(BY_ID[x]["sprint"]), x)):
            t = BY_ID[i]; out.append(f"| {i} | {esc(t['title'])} | {t['agent']} | {t['sprint']} | {t['size']} |")
    return "\n".join(out)

def inject(fname, key, content):
    p = os.path.join(DOCS, fname)
    txt = open(p, encoding="utf-8").read()
    pat = re.compile(rf"(<!-- GENERATED:{key} -->\n).*?(<!-- /GENERATED:{key} -->)", re.S)
    if not pat.search(txt): raise SystemExit(f"marker {key} missing in {fname}")
    open(p, "w", encoding="utf-8").write(pat.sub(lambda m: m.group(1) + content.rstrip("\n") + "\n" + m.group(2), txt))

def main():
    errs, warns = validate()
    for w in warns: print("WARN", w)
    if errs:
        for e in errs: print("ERROR", e)
        sys.exit(1)
    total, path = critical_path()
    print(f"OK: {len(T)} tasks, critical path {len(path)} tasks / {total:.0f} h")
    if "--check" in sys.argv: return
    inject("TASKS.md", "inventory", inventory())
    inject("SPRINT_PLAN.md", "sprints", sprints_md())
    inject("SPRINT_PLAN.md", "workload", workload_matrix())
    inject("AGENT_ASSIGNMENTS.md", "workload", workload_matrix())
    inject("AGENT_ASSIGNMENTS.md", "per-agent", per_agent_lists())
    inject("TASK_DEPENDENCIES.md", "critical-path", crit_md())
    inject("TASK_DEPENDENCIES.md", "milestones", milestone_graph())
    inject("TASK_DEPENDENCIES.md", "sprint-graphs", sprint_graphs())
    inject("TASK_DEPENDENCIES.md", "table", dep_table())
    inject("PROGRESS.md", "progress", progress_md())
    inject("TASK_BREAKDOWN.md", "epics", epics_md())
    json.dump({"generated_from": "tools/delivery/tasks_data.py", "sprints": SPRINTS, "milestones": MILESTONES,
               "agents": AGENTS, "workstreams": WORKSTREAMS, "epics": EPICS,
               "tasks": [dict(t, hours=hours(t)) for t in T]},
              open(os.path.join(DOCS, "tasks.json"), "w"), indent=2, ensure_ascii=False)
    print("Docs regenerated.")

if __name__ == "__main__":
    main()
