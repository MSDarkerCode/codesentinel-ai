"""Manifest and report writers for the public repository.

The repository is public and the datasets are third-party: a committed file may hold counts,
rates, hashes, versions, names of sources and timings, never a code snippet, a function body or
any row content (DATASET_SPECIFICATION §6, LIC-2). Both writers validate first and refuse on
anything that does not look like a plain value; the refusal names the key path, never the value.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from _schema import DataError

#: Keys that would carry dataset content.
FORBIDDEN_KEYS = frozenset(
    {
        "code",
        "func",
        "func_before",
        "func_after",
        "snippet",
        "text",
        "body",
        "content",
        "source_text",
    }
)
#: Plain words, versions, names, flags and hashes only: no braces, semicolons, quotes or newlines.
_SAFE_STRING = re.compile(r"^[A-Za-z0-9._:@/+\- ]{0,120}$")
_SAFE_KEY = re.compile(r"^[A-Za-z0-9._:@/+\-]{1,120}$")
_REPORT_FORBIDDEN = re.compile(r"[{};\x00]")
_REPORT_MAX_LINE = 240


def validate_public(value: object) -> None:
    """Raise `DataError("UNSAFE_PUBLIC_VALUE", where=<key path>)` unless `value` is plain data."""
    stack: list[tuple[str, object]] = [("$", value)]
    while stack:
        path, node = stack.pop()
        if isinstance(node, Mapping):
            for key, child in node.items():
                if not isinstance(key, str) or not _SAFE_KEY.match(key) or key in FORBIDDEN_KEYS:
                    raise DataError("UNSAFE_PUBLIC_VALUE", where=f"{path}.<key>")
                stack.append((f"{path}.{key}", child))
        elif isinstance(node, list | tuple):
            stack.extend((f"{path}[{i}]", child) for i, child in enumerate(node))
        elif node is None or isinstance(node, int):  # bool is an int
            continue
        elif isinstance(node, float):
            if not math.isfinite(node):
                raise DataError("UNSAFE_PUBLIC_VALUE", where=path)
        elif isinstance(node, str):
            if not _SAFE_STRING.match(node):
                raise DataError("UNSAFE_PUBLIC_VALUE", where=path)
        else:
            raise DataError("UNSAFE_PUBLIC_VALUE", where=path)


def write_manifest(path: Path, manifest: Mapping[str, Any]) -> None:
    validate_public(manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _rate(value: object) -> str:
    return "n/a" if not isinstance(value, int | float) else f"{value * 100:.2f}%"


def render_report(manifest: Mapping[str, Any]) -> str:
    """The data report as Markdown, built only from the validated manifest."""
    validate_public(manifest)
    lines = [
        f"# Data report: {manifest['version']} ({manifest['setup']})",
        "",
        "Counts, rates, hashes, versions and timings only. No dataset content is stored here.",
        "",
        "## Sources",
        "",
        "| Source | Licence | Revision | Files | Rows read |",
        "|---|---|---|---|---|",
    ]
    for name, source in sorted(manifest["sources"].items()):
        lines.append(
            f"| {name} | {source['licence_id']} | {source.get('revision') or 'n/a'} "
            f"| {len(source['files'])} | {source['rows_read']} |"
        )
    lines += ["", "## Splits", "", "| Split | Rows | Positive rate |", "|---|---|---|"]
    for split, entry in sorted(manifest["splits"].items()):
        lines.append(f"| {split} | {entry['rows']} | {_rate(entry['positive_rate'])} |")
    features = manifest.get("features")
    if features:
        lines += _features_section(features)
    tokens = manifest.get("tokens")
    if tokens:
        lines += _tokens_section(tokens)
    lines += ["", "## Removed and flagged", "", "| Step | Count |", "|---|---|"]
    for step, count in sorted(manifest["counts"].items()):
        lines.append(f"| {step} | {count} |")
    lines += [
        "",
        "## Devign official split overlap (reported, not removed)",
        "",
        "| Pair | Rows with an exact copy | Rows with a near copy (Jaccard >= 0.9, not exact) |",
        "|---|---|---|",
    ]
    for pair, entry in sorted(manifest["overlap"].items()):
        lines.append(f"| {pair} | {entry['exact_rows']} | {entry['near_rows']} |")
    assertions = manifest["assertions"]
    lines += ["", "## Assertions", "", "| Check | Result |", "|---|---|"]
    for check, result in sorted(assertions.items()):
        lines.append(f"| {check} | {result} |")
    if manifest["warnings"]:
        lines += ["", "## Warnings", ""]
        lines += [f"- {warning}" for warning in manifest["warnings"]]
    pipeline = manifest["pipeline"]
    lines += [
        "",
        "## Pipeline",
        "",
        f"- Pipeline commit: {pipeline['commit']}",
        f"- Seed: {manifest['seed']}",
        f"- MinHash: {pipeline['minhash']['permutations']} permutations, "
        f"token {pipeline['minhash']['gram']}-grams, threshold {pipeline['minhash']['threshold']}",
        "- Grammars: " + ", ".join(f"{k} {v}" for k, v in sorted(pipeline["grammars"].items())),
        "",
        "## Timings (seconds, this machine)",
        "",
        "| Stage | Seconds |",
        "|---|---|",
    ]
    for stage, seconds in manifest["timings_seconds"].items():
        lines.append(f"| {stage} | {seconds} |")
    text = "\n".join(lines) + "\n"
    validate_report_text(text)
    return text


def _features_section(features: Mapping[str, Any]) -> list[str]:
    """Rows in, rows out and exclusions per split, source and reason (T-MLD-004)."""
    lines = [
        "",
        "## Features (serving path)",
        "",
        f"FEATURE_SPEC {features['feature_spec']}, {features['feature_count']} features, "
        f"rule pack {features['rule_pack']}. Unit rule: {features['unit_rule']}.",
        "",
        "| Split | Source | Rows in | Rows out | Excluded | Excluded share |",
        "|---|---|---|---|---|---|",
    ]
    reasons: list[str] = []
    for split, sources in features["splits"].items():
        for source, entry in sources.items():
            lines.append(
                f"| {split} | {source} | {entry['rows_in']} | {entry['rows_out']} "
                f"| {entry['excluded_total']} | {_rate(entry['excluded_share'])} |"
            )
            reasons += [
                f"| {split} | {source} | {reason} | {count} |"
                for reason, count in entry["excluded"].items()
            ]
    lines += ["", "| Split | Source | Exclusion reason | Rows |", "|---|---|---|---|", *reasons]
    lines += [
        "",
        "| Split | Source | Constant feature (one value over the kept rows) |",
        "|---|---|---|",
    ]
    for split, sources in features["splits"].items():
        for source, entry in sources.items():
            names = entry.get("constant_features", [])
            lines += [f"| {split} | {source} | {name} |" for name in names]
            if not names:
                lines.append(f"| {split} | {source} | none |")
    return lines


def _tokens_section(tokens: Mapping[str, Any]) -> list[str]:
    """Rows, exclusions and token lengths of the CodeBERT token files (T-MLD-005)."""
    lines = [
        "",
        "## Tokens (CodeBERT)",
        "",
        f"Tokenizer {tokens['tokenizer_source']} at revision {tokens['tokenizer_revision']}. "
        f"Training uses the first window of {tokens['window_tokens']} tokens. "
        f"Splits written: {' '.join(tokens['splits_written'])} (test is never tokenized here).",
        "",
        "| Split | Source | Rows in | Rows out | Excluded | Cut to window | p50 | p95 | Max |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for split, sources in tokens["splits"].items():
        for source, entry in sources.items():
            lines.append(
                f"| {split} | {source} | {entry['rows_in']} | {entry['rows_out']} "
                f"| {entry['excluded_total']} | {entry['rows_cut_to_first_window']} "
                f"| {entry['n_tokens_p50']} | {entry['n_tokens_p95']} | {entry['n_tokens_max']} |"
            )
    reasons = [
        f"| {split} | {source} | {reason} | {count} |"
        for split, sources in tokens["splits"].items()
        for source, entry in sources.items()
        for reason, count in entry["excluded"].items()
    ]
    if reasons:
        lines += ["", "| Split | Source | Exclusion reason | Rows |", "|---|---|---|---|", *reasons]
    return lines


def validate_report_text(text: str) -> None:
    """The rendered report has no braces, semicolons or very long lines (no code-like content)."""
    for number, line in enumerate(text.split("\n"), start=1):
        if _REPORT_FORBIDDEN.search(line) or len(line) > _REPORT_MAX_LINE:
            raise DataError("UNSAFE_PUBLIC_VALUE", where=f"report line {number}")


def write_report(path: Path, manifest: Mapping[str, Any]) -> None:
    text = render_report(manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
