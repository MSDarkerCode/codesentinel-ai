#!/usr/bin/env python3
"""Set a task's status in tasks_data.py and regenerate TASKS/SPRINT/PROGRESS docs and tasks.json.

Usage:
  python3 tools/delivery/task_status.py T-INF-001 in_progress
  python3 tools/delivery/task_status.py T-INF-001 done
Statuses: todo | in_progress | review | blocked | done
"""
import os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "tools", "delivery", "tasks_data.py")
ALLOWED = {"todo", "in_progress", "review", "blocked", "done"}


def call_end(s, i):
    """Return the index just past the ')' that closes a call whose '(' is at s[i - 1]."""
    depth = 1
    while i < len(s):
        ch = s[i]
        if ch in "\"'":
            i += 1
            while i < len(s) and s[i] != ch:
                i += 2 if s[i] == "\\" else 1
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    sys.exit("Unbalanced parentheses in tasks_data.py")


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ALLOWED:
        sys.exit(__doc__)
    tid, status = sys.argv[1], sys.argv[2]
    s = open(DATA, encoding="utf-8").read()
    original = s
    m = re.search(r'\nt\("%s",' % re.escape(tid), s)
    if not m:
        sys.exit(f"Unknown task {tid}")
    start = m.start() + 1
    end = call_end(s, start + len("t("))
    block = s[start:end]
    close = len(block) - 1
    call = block[:close]
    call = re.sub(r',\s*"(todo|in_progress|review|blocked|done)"\s*$', "", call)
    call = re.sub(r',\s*status="(todo|in_progress|review|blocked|done)"\s*$', "", call)
    new_call = call + (f', "{status}"' if status != "todo" else "")
    block = new_call + block[close:]
    s = s[:start] + block + s[end:]
    open(DATA, "w", encoding="utf-8").write(s)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "delivery", "build_delivery.py")], cwd=ROOT)
    if r.returncode != 0:
        open(DATA, "w", encoding="utf-8").write(original)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "delivery", "build_delivery.py")], cwd=ROOT)
        sys.exit("build_delivery.py failed: fix tasks_data.py (e.g. a 'done' task whose dependency is not done)")
    print(f"{tid} -> {status}")


if __name__ == "__main__":
    main()
