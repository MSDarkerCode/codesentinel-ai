"""Rule file schema (STATIC_ANALYSIS_DESIGN §2) and the compiled rule.

A rule file is a YAML document of our own (`origin: own`, ADR-0012, D-013); it is validated with
pydantic before any query is compiled, so a bad file fails at load time and not on a request.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from tree_sitter import Query

from app.pipeline.parse import SUPPORTED_LANGUAGES, Language

RuleKind = Literal["security", "bug", "quality"]
Severity = Literal["low", "medium", "high", "critical"]
Category = Literal[
    "memory-safety",
    "injection",
    "path-traversal",
    "insecure-deserialization",
    "crypto-misuse",
    "information-exposure",
    "resource-management",
    "error-handling",
    "correctness",
    "concurrency",
    "maintainability",
]

#: MODEL_OUTPUT_SCHEMA §4: the categories a rule of each kind may use.
CATEGORIES_BY_KIND: dict[str, frozenset[str]] = {
    "security": frozenset(
        {
            "memory-safety",
            "injection",
            "path-traversal",
            "insecure-deserialization",
            "crypto-misuse",
            "information-exposure",
        }
    ),
    "bug": frozenset({"resource-management", "error-handling", "correctness", "concurrency"}),
    "quality": frozenset({"maintainability"}),
}

#: Rule id prefix -> the languages a rule with that prefix may target.
PREFIX_LANGUAGES: dict[str, frozenset[str]] = {
    "c": frozenset({"c", "cpp"}),
    "cpp": frozenset({"cpp"}),
    "py": frozenset({"python"}),
    "js": frozenset({"javascript"}),
}

MESSAGE_MAX = 140
REMEDIATION_MAX = 500
_ID = re.compile(r"^(c|cpp|py|js)\.[a-z0-9]+(-[a-z0-9]+)*$")
_PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


class FixtureGlobs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    positive: list[str] = Field(min_length=1)
    negative: list[str] = Field(min_length=1)


class RuleFile(BaseModel):
    """One `rules/packs/{pack}/{rule-id}.yaml`."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=_ID.pattern)
    version: int = Field(ge=1)
    languages: list[Language] = Field(min_length=1)
    kind: RuleKind
    category: Category
    cwe: str | None = Field(default=None, pattern=r"^CWE-[0-9]+$")
    severity: Severity
    confidence: float = Field(ge=0.0, le=1.0)
    #: `prior` until the DS-3 known-good suite measures it (T-MLD-009).
    confidence_basis: Literal["prior", "measured"]
    #: Only our own rules are allowed (D-013); T-MLS-007 enforces the same tag.
    origin: Literal["own"]
    message: str = Field(min_length=1, max_length=MESSAGE_MAX)
    remediation: str = Field(min_length=1, max_length=REMEDIATION_MAX)
    query: str = Field(min_length=1)
    predicate: str | None = None
    anchor: str = Field(default="match", pattern=r"^[a-z_][a-z0-9_]*$")
    references: list[str] = Field(default_factory=list)
    tests: FixtureGlobs
    enabled: bool = True

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.category not in CATEGORIES_BY_KIND[self.kind]:
            raise ValueError(f"category {self.category} does not fit kind {self.kind}")
        prefix = self.id.split(".", 1)[0]
        allowed = PREFIX_LANGUAGES[prefix]
        if not set(self.languages) <= allowed or not set(self.languages):
            raise ValueError(f"languages {self.languages} do not fit the id prefix {prefix}")
        if len(set(self.languages)) != len(self.languages):
            raise ValueError("languages repeat")
        if any(language not in SUPPORTED_LANGUAGES for language in self.languages):
            raise ValueError("unsupported language")
        if self.kind == "security" and self.cwe is None:
            raise ValueError("a security rule needs a CWE")
        return self

    def placeholders(self) -> set[str]:
        return set(_PLACEHOLDER.findall(self.message))


@dataclass(frozen=True, slots=True)
class Rule:
    """A validated rule with its query compiled for each language it targets."""

    file: RuleFile
    pack: str
    queries: dict[Language, Query] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.file.id

    def captures(self, language: Language) -> set[str]:
        query = self.queries[language]
        return {query.capture_name(i) for i in range(query.capture_count)}


PLACEHOLDER = _PLACEHOLDER
