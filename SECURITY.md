# Security Policy

## Reporting a vulnerability

Please report vulnerabilities **privately**. Do not open a public issue or pull request for a security problem.

Use GitHub private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability**
(direct link: <https://github.com/MSDarkerCode/codesentinel-ai/security/advisories/new>).

Include what you found, how to reproduce it, the affected component (web, gateway, ML service or infrastructure) and
the impact you expect. Never include real user code or real credentials in a report.

What to expect:

- Acknowledgement within 72 hours.
- Fix targets by CVSS severity: critical within 7 days, high within 30 days, medium in the next release, low as backlog.
- Credit in the advisory if you want it.

## Supported versions

CodeSentinel AI has no tagged release yet. Only the latest commit on `main` is supported; security fixes land there.
This section will list released versions once the first one ships.

## Scans we run

| Scan                                 | Where                                                          | What fails                                                                |
| ------------------------------------ | -------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Gitleaks (pinned, full git history)  | CI job `security-fast`, and `tools/dev/verify.sh` when installed | Any secret found                                                       |
| `pnpm audit`                         | CI job `security-fast`                                         | High or critical advisories                                               |
| `pip-audit` for `apps/ml`            | CI job `security-fast`                                         | High or critical advisories                                               |
| `pip-audit` for `ml-research`        | CI job `security-fast`                                         | High or critical advisories                                               |

Moderate and low advisories are listed in the job summary and do not fail the build. `pip-audit` does not report a
severity, so each advisory is looked up in the public OSV database; an advisory whose severity cannot be determined is
treated as high.

An advisory can be ignored only through an entry in `security/exceptions.yaml` with a reason and an expiry date no more
than 30 days away, approved by the repository owner. Once the date passes, the entry stops applying.

Only the scans in the table are implemented today. Further checks described in `docs/security/` (static analysis of our
own code, a licence check, scheduled scans) are planned and are not claimed here.
