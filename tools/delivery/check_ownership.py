#!/usr/bin/env python3
"""Check that a task PR only changes paths owned by the task's agent (docs/delivery/CODE_OWNERSHIP.md).

Usage: python3 tools/delivery/check_ownership.py --task T-GW-005 [--base origin/main] [--files a b ...]
Exit 1 on violations. Exceptions: task card field `owned_paths_extra` (glob list) in docs/delivery/tasks/<ID>.md.
"""
import argparse, fnmatch, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def load_yaml_rules(path: Path):
    rules, default, open_all = [], None, []
    for line in path.read_text().splitlines():
        m = re.search(r'pattern:\s*"([^"]+)",\s*owner:\s*([A-Z-]+)(?:,\s*reviewers:\s*\[([^\]]*)\])?', line)
        if m:
            rules.append((m.group(1), m.group(2), [r.strip() for r in (m.group(3) or "").split(",") if r.strip()]))
        elif line.startswith("default:"):
            default = re.search(r"owner:\s*([A-Z-]+)", line).group(1)
        elif line.startswith("open_to_all:"):
            open_all = re.findall(r'"([^"]+)"', line)
    return rules, default, open_all

def match(path: str, pattern: str) -> bool:
    return fnmatch.fnmatch(path, pattern) or (pattern.startswith("**/") and fnmatch.fnmatch(path, pattern[3:]))

def owner_of(path, rules, default):
    best = None
    for pat, own, rev in rules:
        if match(path, pat) and (best is None or len(pat.replace("*", "")) > len(best[0].replace("*", ""))):
            best = (pat, own, rev)
    return (best[1], best[2]) if best else (default, ["HU-OWNER"])

def task_agent(task_id: str) -> str:
    data = json.loads((ROOT / "docs/delivery/tasks.json").read_text())
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t["agent"]
    sys.exit(f"unknown task {task_id}")

def extras(task_id: str):
    card = ROOT / f"docs/delivery/tasks/{task_id}.md"
    if not card.exists():
        return []
    m = re.search(r"owned_paths_extra:\s*\[([^\]]*)\]", card.read_text())
    return [p.strip().strip('"\'') for p in m.group(1).split(",")] if m else []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True); ap.add_argument("--base", default="origin/main")
    ap.add_argument("--files", nargs="*")
    a = ap.parse_args()
    files = a.files if a.files is not None else subprocess.run(
        ["git", "diff", "--name-only", f"{a.base}...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    rules, default, open_all = load_yaml_rules(ROOT / "tools/delivery/ownership.yaml")
    agent, extra = task_agent(a.task), extras(a.task)
    bad, reviewers = [], set()
    for f in files:
        if any(match(f, p) for p in open_all + extra) or f == "tools/delivery/tasks_data.py":
            continue
        own, rev = owner_of(f, rules, default)
        reviewers.update(rev)
        if own != agent and agent != "HU-OWNER":
            bad.append((f, own))
    for f, own in bad:
        print(f"OWNERSHIP: {f} is owned by {own}, task {a.task} is assigned to {agent}")
    print("Required reviewers:", ", ".join(sorted(reviewers - {agent})) or "none beyond DA-LEAD + owner")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
