"""Load, validate and compile the rule packs (STATIC_ANALYSIS_DESIGN §2, §5).

Rule files are our own YAML, read with `safe_load`; every query is compiled once per language when
the packs load, so a broken rule fails at start-up and never on a request.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError
from tree_sitter import Language as TSLanguage
from tree_sitter import Query, QueryError

from app.pipeline.parse import _LANGUAGE_CAPSULES, SUPPORTED_LANGUAGES, Language
from app.pipeline.rules import predicates_c, predicates_js, predicates_py  # noqa: F401 - register
from app.pipeline.rules.model import Rule, RuleFile
from app.pipeline.rules.predicates import PREDICATES

PACKS_DIR = Path(__file__).parent / "packs"


class RuleLoadError(Exception):
    """A rule file or the pack manifest is invalid. The message names files and fields only."""


@dataclass(frozen=True, slots=True)
class PackManifest:
    version: str
    languages: dict[str, tuple[str, ...]]


@lru_cache(maxsize=1)
def _languages() -> dict[Language, TSLanguage]:
    return {name: TSLanguage(_LANGUAGE_CAPSULES[name]()) for name in SUPPORTED_LANGUAGES}


def read_manifest(packs_dir: Path = PACKS_DIR) -> PackManifest:
    try:
        raw = yaml.safe_load((packs_dir / "pack.yaml").read_text(encoding="utf-8"))
        packs = {str(name): tuple(langs) for name, langs in raw["packs"].items()}
        version = str(raw["version"])
    except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError) as error:
        raise RuleLoadError(f"pack.yaml is unreadable ({type(error).__name__})") from error
    for name, langs in packs.items():
        if not langs or any(language not in SUPPORTED_LANGUAGES for language in langs):
            raise RuleLoadError(f"pack {name} lists an unsupported language")
    return PackManifest(version, packs)


def read_rule_file(path: Path) -> RuleFile:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        rule = RuleFile.model_validate(raw)
    except (OSError, yaml.YAMLError) as error:
        raise RuleLoadError(f"{path.name}: unreadable ({type(error).__name__})") from error
    except ValidationError as error:
        fields = ", ".join(
            ".".join(str(part) for part in e["loc"]) or e["msg"].removeprefix("Value error, ")
            for e in error.errors()
        )
        raise RuleLoadError(f"{path.name}: invalid ({fields})") from error
    if path.stem != rule.id:
        raise RuleLoadError(f"{path.name}: the file name must be the rule id {rule.id}")
    return rule


def compile_rule(rule_file: RuleFile, pack: str) -> Rule:
    queries: dict[Language, Query] = {}
    for language in rule_file.languages:
        try:
            queries[language] = Query(_languages()[language], rule_file.query)
        except QueryError as error:
            raise RuleLoadError(f"{rule_file.id}: query does not compile for {language}") from error
    rule = Rule(rule_file, pack, queries)
    for language in rule_file.languages:
        captures = rule.captures(language)
        if rule_file.anchor not in captures:
            raise RuleLoadError(f"{rule_file.id}: anchor @{rule_file.anchor} is not captured")
        unknown = rule_file.placeholders() - captures
        if unknown:
            raise RuleLoadError(f"{rule_file.id}: message uses uncaptured {sorted(unknown)}")
    if rule_file.predicate is not None and rule_file.predicate not in PREDICATES:
        raise RuleLoadError(f"{rule_file.id}: unknown predicate {rule_file.predicate}")
    return rule


def load_pack(name: str, packs_dir: Path = PACKS_DIR) -> tuple[Rule, ...]:
    manifest = read_manifest(packs_dir)
    if name not in manifest.languages:
        raise RuleLoadError(f"unknown pack {name}")
    rules: list[Rule] = []
    seen: set[str] = set()
    for path in sorted((packs_dir / name).glob("*.yaml")):
        rule_file = read_rule_file(path)
        if rule_file.id in seen:
            raise RuleLoadError(f"{rule_file.id}: defined twice")
        seen.add(rule_file.id)
        if not set(rule_file.languages) <= set(manifest.languages[name]):
            raise RuleLoadError(f"{rule_file.id}: languages outside pack {name}")
        rules.append(compile_rule(rule_file, name))
    return tuple(rules)


@lru_cache(maxsize=1)
def pack_version() -> str:
    return read_manifest().version


@cache
def _cached_pack(name: str) -> tuple[Rule, ...]:
    return load_pack(name)


def default_packs(language: Language) -> tuple[str, ...]:
    """The core packs of a language, in manifest order (INFERENCE_PIPELINE §3)."""
    manifest = read_manifest()
    return tuple(name for name, langs in manifest.languages.items() if language in langs)


def rules_for(language: Language, packs: tuple[str, ...] | None = None) -> tuple[Rule, ...]:
    """Enabled rules of the given packs (default: the language's core packs) for a language."""
    names = packs if packs is not None else default_packs(language)
    return tuple(
        rule
        for name in names
        for rule in _cached_pack(name)
        if rule.file.enabled and language in rule.file.languages
    )
