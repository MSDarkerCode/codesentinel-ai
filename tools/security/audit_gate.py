#!/usr/bin/env python3
"""Dependency audit gate for CI (T-SEC-001, docs/security/DEPENDENCY_SECURITY.md).

Reads `pnpm audit --json` and `pip-audit -f json` output and fails only on high or critical findings.
Moderate and low findings are reported without failing. Standard library only.

pip-audit reports no severity, so each advisory is looked up in OSV (https://api.osv.dev, no token).
A finding whose severity cannot be determined is treated as high: the gate fails closed.

Exit codes: 0 pass, 1 gate failed, 2 usage error, invalid input or invalid exceptions file.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

OSV_URL = "https://api.osv.dev/v1/vulns/"
MAX_EXCEPTION_DAYS = 30
RANK = {"unknown": 4, "critical": 3, "high": 2, "moderate": 1, "low": 0}
BLOCKING = ("critical", "high", "unknown")
FetchFn = Callable[[str], "dict[str, Any] | None"]


class GateError(Exception):
    """Invalid input; the gate cannot decide, so it fails closed (exit 2)."""


@dataclass
class Finding:
    ecosystem: str
    package: str
    version: str
    ids: list[str]
    severity: str
    title: str = ""
    fix: str = ""


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    ignored: list[tuple[Finding, dict[str, Any]]] = field(default_factory=list)
    expired: list[dict[str, Any]] = field(default_factory=list)
    stale: list[dict[str, Any]] = field(default_factory=list)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.severity in BLOCKING]


# ---------------------------------------------------------------- CVSS

_AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}
_AC = {"L": 0.77, "H": 0.44}
_UI = {"N": 0.85, "R": 0.62}
_CIA = {"H": 0.56, "L": 0.22, "N": 0.0}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3_score(vector: str) -> float | None:
    """CVSS v3.x base score from a vector string; None when it is not a valid v3 vector."""
    parts = vector.split("/")
    if not parts[0].startswith("CVSS:3"):
        return None
    try:
        m = dict(p.split(":", 1) for p in parts[1:])
        scope_changed = m["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[m["PR"]]
        iss = 1 - (1 - _CIA[m["C"]]) * (1 - _CIA[m["I"]]) * (1 - _CIA[m["A"]])
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
        exploit = 8.22 * _AV[m["AV"]] * _AC[m["AC"]] * pr * _UI[m["UI"]]
    except (KeyError, ValueError):
        return None
    if impact <= 0:
        return 0.0
    raw = 1.08 * (impact + exploit) if scope_changed else impact + exploit
    return _roundup(min(raw, 10.0))


def band(score: float) -> str:
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "moderate"
    return "low"


def _normalise(label: str) -> str | None:
    label = label.strip().lower()
    return {"critical": "critical", "high": "high", "moderate": "moderate", "medium": "moderate", "low": "low"}.get(label)


def severity_from_osv(vuln: dict[str, Any]) -> str | None:
    """Severity of one OSV record: the GitHub advisory label when present, else the CVSS v3 score."""
    label = (vuln.get("database_specific") or {}).get("severity")
    if isinstance(label, str) and _normalise(label):
        return _normalise(label)
    for entry in vuln.get("severity") or []:
        score = cvss3_score(str(entry.get("score", "")))
        if score is not None:
            return band(score)
    return None


def osv_fetch(vuln_id: str) -> dict[str, Any] | None:
    try:
        with urllib.request.urlopen(OSV_URL + vuln_id, timeout=20) as resp:  # noqa: S310 - fixed https URL
            data = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def resolve_pip_severity(ids: list[str], fetch: FetchFn) -> str:
    """Highest severity over the advisory id and its aliases; unknown when none can be determined."""
    best: str | None = None
    for vuln_id in ids:
        record = fetch(vuln_id)
        sev = severity_from_osv(record) if record else None
        if sev and (best is None or RANK[sev] > RANK[best]):
            best = sev
    return best or "unknown"


# ---------------------------------------------------------------- parsing


def parse_pnpm(data: Any) -> list[Finding]:
    if not isinstance(data, dict) or not isinstance(data.get("advisories"), dict):
        raise GateError("pnpm audit output has no 'advisories' object")
    out: list[Finding] = []
    for adv in data["advisories"].values():
        sev = _normalise(str(adv.get("severity", ""))) or "unknown"
        ids = [str(adv["github_advisory_id"])] if adv.get("github_advisory_id") else []
        ids += [str(c) for c in adv.get("cves") or []]
        if not ids:
            ids = [str(adv.get("id", "unknown"))]
        out.append(
            Finding(
                "npm",
                str(adv.get("module_name", "?")),
                str(adv.get("vulnerable_versions", "")),
                ids,
                sev,
                str(adv.get("title", "")),
                str(adv.get("patched_versions", "")),
            )
        )
    return out


def parse_pip(data: Any, fetch: FetchFn) -> list[Finding]:
    if not isinstance(data, dict) or not isinstance(data.get("dependencies"), list):
        raise GateError("pip-audit output has no 'dependencies' list")
    out: list[Finding] = []
    seen: set[tuple[str, str, str]] = set()
    for dep in data["dependencies"]:
        for vuln in dep.get("vulns") or []:  # entries that were skipped have no 'vulns'
            key = (str(dep.get("name")), str(dep.get("version")), str(vuln.get("id")))
            if key in seen:  # pip-audit can list one advisory twice
                continue
            seen.add(key)
            ids = [str(vuln["id"])] + [str(a) for a in vuln.get("aliases") or []]
            out.append(
                Finding(
                    "pypi",
                    str(dep.get("name", "?")),
                    str(dep.get("version", "")),
                    ids,
                    resolve_pip_severity(ids, fetch),
                    str(vuln.get("description", "")).strip().splitlines()[0][:120] if vuln.get("description") else "",
                    ", ".join(vuln.get("fix_versions") or []),
                )
            )
    return out


# ---------------------------------------------------------------- exceptions


def load_exceptions(path: Path, today: dt.date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (active, expired). Any malformed entry is an error, never a silent ignore."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError(f"cannot read exceptions file {path}: {exc}") from exc
    entries = data.get("exceptions") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise GateError(f"{path}: expected an object with an 'exceptions' list")
    active: list[dict[str, Any]] = []
    expired: list[dict[str, Any]] = []
    for entry in entries:
        try:
            ident, eco, reason = entry["id"], entry["ecosystem"], entry["reason"]
            added = dt.date.fromisoformat(entry["added"])
            expires = dt.date.fromisoformat(entry["expires"])
        except (KeyError, TypeError, ValueError) as exc:
            raise GateError(f"{path}: invalid exception entry {entry!r}: {exc!r}") from exc
        if eco not in ("npm", "pypi") or not str(ident).strip() or not str(reason).strip():
            raise GateError(f"{path}: exception {ident!r} needs a non-empty id and reason and ecosystem npm or pypi")
        if expires > added + dt.timedelta(days=MAX_EXCEPTION_DAYS):
            raise GateError(f"{path}: exception {ident!r} expires more than {MAX_EXCEPTION_DAYS} days after it was added")
        (active if expires >= today else expired).append(entry)
    return active, expired


# ---------------------------------------------------------------- evaluation


def evaluate(findings: list[Finding], active: list[dict[str, Any]], expired: list[dict[str, Any]]) -> Report:
    report = Report(expired=expired)
    used: set[int] = set()
    for finding in findings:
        match = next(
            (
                (i, e)
                for i, e in enumerate(active)
                if e["ecosystem"] == finding.ecosystem and e["id"] in finding.ids
            ),
            None,
        )
        if match:
            used.add(match[0])
            report.ignored.append((finding, match[1]))
        else:
            report.findings.append(finding)
    report.stale = [e for i, e in enumerate(active) if i not in used]
    return report


def render(report: Report) -> str:
    lines = ["## Dependency audit", ""]
    counts = {s: sum(1 for f in report.findings if f.severity == s) for s in RANK}
    lines.append("Findings: " + ", ".join(f"{n} {s}" for s, n in counts.items()) + f"; {len(report.ignored)} ignored.")
    lines.append("")
    for f in sorted(report.findings, key=lambda x: -RANK[x.severity]):
        flag = "FAIL" if f.severity in BLOCKING else "report"
        lines.append(
            f"- [{flag}] {f.severity.upper()} {f.ecosystem} {f.package} {f.version} {', '.join(f.ids)}"
            + (f" (fix: {f.fix})" if f.fix else "")
            + (f" {f.title}" if f.title else "")
        )
    for f, e in report.ignored:
        lines.append(f"- [ignored until {e['expires']}] {f.severity.upper()} {f.ecosystem} {f.package} {e['id']}: {e['reason']}")
    for e in report.expired:
        lines.append(f"- [expired exception, no longer ignored] {e['ecosystem']} {e['id']} (expired {e['expires']})")
    for e in report.stale:
        lines.append(f"- [unused exception, remove it] {e['ecosystem']} {e['id']}")
    if not report.findings and not report.ignored:
        lines.append("No known vulnerabilities.")
    lines.append("")
    lines.append("Result: " + ("FAILED (high, critical or unknown severity present)" if report.blocking else "passed"))
    return "\n".join(lines)


def _load_json(path: str) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError(f"cannot read audit output {path}: {exc}") from exc


def main(argv: list[str] | None = None, fetch: FetchFn = osv_fetch, today: dt.date | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pnpm", action="append", default=[], metavar="FILE", help="pnpm audit --json output")
    parser.add_argument("--pip", action="append", default=[], metavar="FILE", help="pip-audit -f json output")
    parser.add_argument("--exceptions", default="security/exceptions.yaml", metavar="FILE")
    args = parser.parse_args(argv)
    if not args.pnpm and not args.pip:
        parser.error("give at least one --pnpm or --pip input")
    try:
        active, expired = load_exceptions(Path(args.exceptions), today or dt.datetime.now(dt.timezone.utc).date())
        findings: list[Finding] = []
        for p in args.pnpm:
            findings += parse_pnpm(_load_json(p))
        for p in args.pip:
            findings += parse_pip(_load_json(p), fetch)
    except GateError as exc:
        print(f"audit gate error: {exc}", file=sys.stderr)
        return 2
    report = evaluate(findings, active, expired)
    text = render(report)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    return 1 if report.blocking else 0


if __name__ == "__main__":
    sys.exit(main())
