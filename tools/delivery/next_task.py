#!/usr/bin/env python3
"""Show ready tasks, or one task card with everything needed to start it.

Usage:
  python3 tools/delivery/next_task.py                # ready tasks (all deps done), owner tasks first
  python3 tools/delivery/next_task.py --sprint S3    # ready tasks in one sprint
  python3 tools/delivery/next_task.py --show T-GW-005  # full card + deps status + reading list + handoffs
  python3 tools/delivery/next_task.py --progress     # counts per status and current sprint
"""
import argparse, glob, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = json.load(open(os.path.join(ROOT, "docs", "delivery", "tasks.json"), encoding="utf-8"))
TASKS = DATA["tasks"]
BY_ID = {t["id"]: t for t in TASKS}
SPRINT_ORDER = {s: i for i, s in enumerate(sorted({t["sprint"] for t in TASKS}, key=lambda s: int(s[1:])))}

# Doc names used in task refs -> path
DOC_PATHS = {}
for p in glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True):
    DOC_PATHS.setdefault(os.path.basename(p)[:-3], os.path.relpath(p, ROOT))
for p in glob.glob(os.path.join(ROOT, "docs", "architecture", "ADR", "0*.md")):
    DOC_PATHS["ADR-" + os.path.basename(p)[:4]] = os.path.relpath(p, ROOT)

ROLE_READING = {
    "DA-INFRA": ["docs/operations/", "docs/architecture/TECH_STACK.md", "docs/architecture/DEPENDENCIES.md"],
    "DA-FE": ["docs/frontend/", "docs/architecture/DESIGN_SYSTEM.md"],
    "DA-BE": ["docs/backend/", "docs/data/", "docs/architecture/API_CONTRACTS.md", "docs/architecture/REDIS_DESIGN.md"],
    "DA-ML": ["docs/ml/", "docs/analysis/", "docs/security/UNTRUSTED_CODE_HANDLING.md"],
    "DA-AI": ["docs/ai/", "docs/security/SECRET_DETECTION.md"],
    "DA-QA": ["docs/testing/", "docs/delivery/TESTING_STRATEGY.md"],
    "DA-SEC": ["docs/security/", "docs/architecture/SECURITY.md"],
    "DA-DOC": ["docs/ai/RAG_ARCHITECTURE.md", "docs/ai/CHUNKING_STRATEGY.md"],
    "DA-LEAD": ["docs/delivery/"],
    "HU-OWNER": ["docs/delivery/TASKS.md"],
}


def ready():
    return [t for t in TASKS if t["status"] == "todo" and all(BY_ID[d]["status"] == "done" for d in t["deps"] if d in BY_ID)]


def sort_key(t):
    return (SPRINT_ORDER[t["sprint"]], 0 if t["agent"] == "HU-OWNER" else 1, t["id"])


def show(tid):
    t = BY_ID.get(tid)
    if not t:
        sys.exit(f"Unknown task {tid}")
    print(f"# {t['id']}  {t['title']}")
    print(f"Agent role: {t['agent']} · Sprint: {t['sprint']} · Size: {t['size']} · Status: {t['status']}")
    print(f"Deliverable: {t['deliverable']}")
    print(f"Acceptance: {t['acceptance']}")
    print("\nDependencies:")
    for d in t["deps"] or []:
        dt = BY_ID.get(d, {})
        print(f"  - {d} [{dt.get('status', '?')}] {dt.get('title', '')}")
    if not t["deps"]:
        print("  - none")
    blocked = [d for d in t["deps"] if BY_ID.get(d, {}).get("status") != "done"]
    if blocked:
        print(f"\n!! NOT READY: unfinished dependencies {', '.join(blocked)}")
    print("\nReferences (read these sections first):")
    for r in t["refs"]:
        path = DOC_PATHS.get(r)
        print(f"  - {r}" + (f" -> {path}" if path else ""))
    print("\nRole reading list:")
    for p in ROLE_READING.get(t["agent"], []):
        print(f"  - {p}")
    hs = sorted(glob.glob(os.path.join(ROOT, "docs", "delivery", "handoffs", "T-*.md")))
    rel = [h for h in hs if any(os.path.basename(h).startswith(d) for d in t["deps"])]
    print("\nHandoff notes from dependencies:")
    for h in rel:
        print(f"  - {os.path.relpath(h, ROOT)}")
    if not rel:
        print("  - none found")
    slug = re.sub(r"[^a-z0-9]+", "-", t["title"].lower()).strip("-")[:40]
    print(f"\nBranch: task/{t['id']}-{slug}")


def progress():
    counts = {}
    for t in TASKS:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    open_sprints = sorted({t["sprint"] for t in TASKS if t["status"] != "done"}, key=lambda s: SPRINT_ORDER[s])
    print("Status counts:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print("Earliest open sprint:", open_sprints[0] if open_sprints else "none (all done)")
    for s in open_sprints[:2]:
        rows = [t for t in TASKS if t["sprint"] == s]
        print(f"  {s}: " + " ".join(f"{t['id']}({t['status']})" for t in rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show")
    ap.add_argument("--sprint")
    ap.add_argument("--progress", action="store_true")
    a = ap.parse_args()
    if a.show:
        return show(a.show)
    if a.progress:
        return progress()
    rows = sorted(ready(), key=sort_key)
    if a.sprint:
        rows = [t for t in rows if t["sprint"] == a.sprint]
    inprog = [t for t in TASKS if t["status"] in ("in_progress", "review", "blocked")]
    if inprog:
        print("Open work (finish these first):")
        for t in inprog:
            print(f"  {t['id']} [{t['status']}] {t['title']}")
        print()
    if not rows:
        print("No ready tasks. Check blocked tasks and owner (T-HUM) tasks.")
        return
    print("Ready tasks (dependencies done), in recommended order:")
    for t in rows:
        who = "YOU (owner)" if t["agent"] == "HU-OWNER" else t["agent"]
        print(f"  {t['id']:<11} {t['sprint']:<4} {t['size']:<3} {who:<12} {t['title']}")


if __name__ == "__main__":
    main()
