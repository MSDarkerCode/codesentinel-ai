"""Unit tests for audit_gate.py. Run: python3 -m unittest discover -s tools/security -v"""

import contextlib
import datetime as dt
import io
import json
import tempfile
import unittest
from pathlib import Path

import audit_gate as g

TODAY = dt.date(2026, 6, 1)


def osv_db(**records):
    return lambda vid: records.get(vid)


def pnpm(*advs):
    return {"advisories": {str(i): a for i, a in enumerate(advs)}, "metadata": {}}


def adv(sev, ghsa="GHSA-xxxx-xxxx-xxxx"):
    return {"github_advisory_id": ghsa, "severity": sev, "module_name": "lodash", "vulnerable_versions": "<4.17.21",
            "patched_versions": ">=4.17.21", "title": "t", "cves": []}


def pip(*vulns, skipped=False):
    deps = [{"name": "jinja2", "version": "2.10", "vulns": list(vulns)}]
    if skipped:
        deps.append({"name": "local", "skip_reason": "not on PyPI"})
    return {"dependencies": deps}


class Cvss(unittest.TestCase):
    def test_known_scores(self):
        self.assertEqual(g.cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"), 9.8)
        self.assertEqual(g.cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N"), 6.1)
        self.assertEqual(g.cvss3_score("CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:N"), 0.0)

    def test_invalid_or_v4_is_none(self):
        self.assertIsNone(g.cvss3_score("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"))
        self.assertIsNone(g.cvss3_score("garbage"))
        self.assertIsNone(g.cvss3_score("CVSS:3.1/AV:X"))

    def test_bands(self):
        self.assertEqual([g.band(s) for s in (9.0, 7.0, 6.9, 4.0, 3.9)], ["critical", "high", "moderate", "moderate", "low"])


class Severity(unittest.TestCase):
    def test_label_wins_over_vector(self):
        rec = {"database_specific": {"severity": "MODERATE"}, "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}
        self.assertEqual(g.severity_from_osv(rec), "moderate")

    def test_vector_when_no_label(self):
        rec = {"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}
        self.assertEqual(g.severity_from_osv(rec), "critical")

    def test_none_when_nothing_usable(self):
        self.assertIsNone(g.severity_from_osv({}))

    def test_highest_over_aliases(self):
        db = osv_db(**{"PYSEC-1": {}, "GHSA-a": {"database_specific": {"severity": "HIGH"}}, "CVE-1": {"database_specific": {"severity": "LOW"}}})
        self.assertEqual(g.resolve_pip_severity(["PYSEC-1", "GHSA-a", "CVE-1"], db), "high")

    def test_unknown_when_lookup_fails(self):
        self.assertEqual(g.resolve_pip_severity(["PYSEC-1"], lambda _: None), "unknown")


class Parsing(unittest.TestCase):
    def test_pnpm_severities(self):
        found = g.parse_pnpm(pnpm(adv("high"), adv("moderate"), adv("weird")))
        self.assertEqual([f.severity for f in found], ["high", "moderate", "unknown"])

    def test_pnpm_malformed_fails_closed(self):
        with self.assertRaises(g.GateError):
            g.parse_pnpm({"error": {"code": "ERR_PNPM_AUDIT_BAD_RESPONSE"}})

    def test_pip_skips_entries_without_vulns(self):
        self.assertEqual(g.parse_pip(pip(skipped=True), lambda _: None), [])

    def test_pip_duplicate_advisory_counted_once(self):
        vuln = {"id": "PYSEC-1", "aliases": [], "fix_versions": [], "description": "x"}
        self.assertEqual(len(g.parse_pip(pip(vuln, vuln), lambda _: None)), 1)

    def test_pip_malformed_fails_closed(self):
        with self.assertRaises(g.GateError):
            g.parse_pip([], lambda _: None)


class Exceptions(unittest.TestCase):
    def write(self, entries):
        d = tempfile.mkdtemp()
        p = Path(d) / "e.yaml"
        p.write_text(json.dumps({"exceptions": entries}))
        return p

    def entry(self, **kw):
        base = {"id": "GHSA-xxxx-xxxx-xxxx", "ecosystem": "npm", "reason": "no fix yet", "added": "2026-05-25", "expires": "2026-06-10"}
        return {**base, **kw}

    def test_active_and_expired_split(self):
        active, expired = g.load_exceptions(self.write([self.entry(), self.entry(id="B", expires="2026-05-30")]), TODAY)
        self.assertEqual([e["id"] for e in active], ["GHSA-xxxx-xxxx-xxxx"])
        self.assertEqual([e["id"] for e in expired], ["B"])

    def test_rejects_long_expiry_missing_reason_and_bad_ecosystem(self):
        for bad in (self.entry(expires="2026-07-30"), self.entry(reason=" "), self.entry(ecosystem="go")):
            with self.assertRaises(g.GateError):
                g.load_exceptions(self.write([bad]), TODAY)

    def test_rejects_missing_field(self):
        e = self.entry()
        del e["expires"]
        with self.assertRaises(g.GateError):
            g.load_exceptions(self.write([e]), TODAY)


class Gate(unittest.TestCase):
    def run_gate(self, pnpm_data=None, pip_data=None, entries=(), fetch=lambda _: None):
        d = Path(tempfile.mkdtemp())
        (d / "e.yaml").write_text(json.dumps({"exceptions": list(entries)}))
        argv = ["--exceptions", str(d / "e.yaml")]
        for name, data, flag in (("p.json", pnpm_data, "--pnpm"), ("q.json", pip_data, "--pip")):
            if data is not None:
                (d / name).write_text(json.dumps(data))
                argv += [flag, str(d / name)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = g.main(argv, fetch=fetch, today=TODAY)
        return code, out.getvalue()

    def test_clean_passes(self):
        self.assertEqual(self.run_gate(pnpm_data=pnpm(), pip_data=pip())[0], 0)

    def test_moderate_and_low_report_without_failing(self):
        code, out = self.run_gate(pnpm_data=pnpm(adv("moderate"), adv("low")))
        self.assertEqual(code, 0)
        self.assertIn("[report] MODERATE", out)

    def test_high_and_critical_fail(self):
        for sev in ("high", "critical"):
            self.assertEqual(self.run_gate(pnpm_data=pnpm(adv(sev)))[0], 1)

    def test_pip_high_via_osv_fails_and_moderate_passes(self):
        vuln = {"id": "PYSEC-1", "aliases": ["GHSA-a"], "fix_versions": ["3.0"], "description": "x"}
        high = osv_db(**{"GHSA-a": {"database_specific": {"severity": "HIGH"}}})
        mod = osv_db(**{"GHSA-a": {"database_specific": {"severity": "MODERATE"}}})
        self.assertEqual(self.run_gate(pip_data=pip(vuln), fetch=high)[0], 1)
        self.assertEqual(self.run_gate(pip_data=pip(vuln), fetch=mod)[0], 0)

    def test_pip_unknown_severity_fails_closed(self):
        vuln = {"id": "PYSEC-1", "aliases": [], "fix_versions": [], "description": "x"}
        self.assertEqual(self.run_gate(pip_data=pip(vuln), fetch=lambda _: None)[0], 1)

    def test_active_exception_ignores_until_expiry(self):
        e = {"id": "GHSA-xxxx-xxxx-xxxx", "ecosystem": "npm", "reason": "no fix yet", "added": "2026-05-25", "expires": "2026-06-10"}
        code, out = self.run_gate(pnpm_data=pnpm(adv("high")), entries=[e])
        self.assertEqual(code, 0)
        self.assertIn("ignored until 2026-06-10", out)
        expired = {**e, "expires": "2026-05-31"}
        code, out = self.run_gate(pnpm_data=pnpm(adv("high")), entries=[expired])
        self.assertEqual(code, 1)
        self.assertIn("expired exception", out)

    def test_exception_is_ecosystem_scoped_and_stale_reported(self):
        e = {"id": "GHSA-xxxx-xxxx-xxxx", "ecosystem": "pypi", "reason": "r", "added": "2026-05-25", "expires": "2026-06-10"}
        code, out = self.run_gate(pnpm_data=pnpm(adv("high")), entries=[e])
        self.assertEqual(code, 1)
        self.assertIn("unused exception", out)

    def test_bad_input_exits_2(self):
        self.assertEqual(self.run_gate(pnpm_data={"nope": 1})[0], 2)

    def test_missing_input_file_exits_2(self):
        d = Path(tempfile.mkdtemp())
        (d / "e.yaml").write_text('{"exceptions": []}')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(g.main(["--exceptions", str(d / "e.yaml"), "--pnpm", str(d / "absent.json")], today=TODAY), 2)


if __name__ == "__main__":
    unittest.main()
