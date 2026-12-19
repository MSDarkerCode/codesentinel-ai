"""Stage 2: language detection (DATA_PREPROCESSING §3, FR-ML-01).

Order of decision: an explicit hint, then a known file extension, then scoring. Scoring parses the
snippet with all four grammars under one shared time budget and scores each by the share of source
bytes that are *not* inside error nodes. Near-ties are broken by node types and tokens read from
each candidate's own tree, never from comments or string literals. Nothing here recurses.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.pipeline.errors import PipelineError
from app.pipeline.parse import SUPPORTED_LANGUAGES, Deadline, Language, Parsed, parse
from app.pipeline.sanitize import CleanSource

#: Best candidate must reach this score, else the snippet is not one of the four languages.
MIN_SCORE = 0.6
#: Candidates this close to the best are a tie and go to the marker tie-break.
TIE_MARGIN = 0.1

_EXTENSIONS: dict[str, Language] = {
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
}

#: Subtrees whose content is text, not code: markers inside them never count.
_OPAQUE = frozenset(
    {
        "ERROR",
        "comment",
        "string",
        "string_literal",
        "string_content",
        "raw_string_literal",
        "concatenated_string",
        "template_string",
        "char_literal",
        "system_lib_string",
    }
)

_C_MARKERS = frozenset(
    {
        "preproc_include",
        "preproc_def",
        "preproc_function_def",
        "preproc_ifdef",
        "preproc_if",
        "type_definition",
        "struct_specifier",
        "union_specifier",
        "enum_specifier",
        "sizeof_expression",
        "pointer_declarator",
        "storage_class_specifier",
        "sized_type_specifier",
        "primitive_type",
        "goto_statement",
        "field_expression",
        "->",
    }
)
_CPP_ONLY = frozenset(
    {
        "class_specifier",
        "template_declaration",
        "namespace_definition",
        "qualified_identifier",
        "using_declaration",
        "access_specifier",
        "reference_declarator",
        "lambda_expression",
        "new_expression",
        "delete_expression",
        "catch_clause",
        "static_assert_declaration",
        "linkage_specification",
        "field_initializer_list",
        "placeholder_type_specifier",
        "template_type",
        "namespace_identifier",
        "nullptr",
    }
)
#: C++ reserved words that C allows as names.
_CPP_KEYWORDS = frozenset(
    {
        "catch",
        "class",
        "delete",
        "explicit",
        "export",
        "friend",
        "mutable",
        "namespace",
        "new",
        "nullptr",
        "operator",
        "private",
        "protected",
        "public",
        "template",
        "this",
        "throw",
        "try",
        "typename",
        "using",
        "virtual",
    }
)
#: C tree nodes that name a value or member. A keyword read as a type name (`class A {};`,
#: `delete p;`) is a C++ construct, not a C identifier.
_NAME_NODES = frozenset({"identifier", "field_identifier"})
_MARKERS: dict[Language, frozenset[str]] = {
    "python": frozenset(
        {
            "function_definition",
            "import_statement",
            "import_from_statement",
            "elif_clause",
            "decorated_definition",
            "pass_statement",
            "with_statement",
            "except_clause",
            "lambda",
            "list_comprehension",
            "dictionary_comprehension",
            "set_comprehension",
            "generator_expression",
            "interpolation",
            "raise_statement",
            "assert_statement",
            "global_statement",
            "none",
            "attribute",
            "slice",
        }
    ),
    "javascript": frozenset(
        {
            "function_declaration",
            "arrow_function",
            "lexical_declaration",
            "variable_declaration",
            "import_statement",
            "export_statement",
            "class_declaration",
            "generator_function_declaration",
            "function_expression",
            "await_expression",
            "member_expression",
            "for_in_statement",
            "template_substitution",
            "this",
            "undefined",
            "===",
            "!==",
            "=>",
        }
    ),
    "c": _C_MARKERS,
    "cpp": _C_MARKERS | _CPP_ONLY,
}


@dataclass(frozen=True, slots=True)
class Detection:
    """The detected language, how it was decided, and its parse when scoring produced one."""

    language: Language
    confidence: float
    #: "hint" | "extension" | "score" | "tiebreak"
    method: str
    parsed: Parsed | None = None


def marker_hits(
    parsed: Parsed,
    markers: Iterable[str] | None = None,
    *,
    skip_starts: frozenset[int] = frozenset(),
) -> int:
    """Count marker node types and tokens in the tree, outside error, comment and string nodes.

    A marker node that starts at a byte offset in `skip_starts` does not count.
    """
    wanted = frozenset(markers) if markers is not None else _MARKERS[parsed.language]
    hits = 0
    stack = [parsed.root]
    while stack:
        node = stack.pop()
        if node.type in _OPAQUE or node.is_error or node.is_missing:
            continue
        if node.type in wanted and node.start_byte not in skip_starts:
            hits += 1
        stack.extend(node.children)
    return hits


def _unsupported() -> PipelineError:
    return PipelineError(
        "UNSUPPORTED_LANGUAGE", "NOT_RECOGNISED", supported=list(SUPPORTED_LANGUAGES)
    )


def _score_all(clean: CleanSource, deadline: Deadline) -> dict[Language, Parsed]:
    return {
        lang: parse(clean, lang, deadline=deadline, max_error_coverage=None)
        for lang in SUPPORTED_LANGUAGES
    }


def keyword_identifiers(c: Parsed) -> frozenset[int]:
    """Start offsets of C++ keywords that the C tree reads as plain identifiers.

    `int new = 1;` and `return delete(p);` are valid C: the C++ keyword is just a name. The C++
    grammar reads the same token as a keyword and builds a C++-only node (`new_expression`,
    `delete_expression`) that starts there.
    """
    starts: set[int] = set()
    stack = [c.root]
    while stack:
        node = stack.pop()
        if node.type in _OPAQUE or node.is_error:
            continue
        if node.type in _NAME_NODES:
            if c.source[node.start_byte : node.end_byte].decode("ascii", "ignore") in _CPP_KEYWORDS:
                starts.add(node.start_byte)
        else:
            stack.extend(node.children)
    return frozenset(starts)


def _tiebreak_c_cpp(c: Parsed, cpp: Parsed) -> Language:
    """C++ needs a C++-only node that is not just a C identifier spelled like a C++ keyword."""
    return "cpp" if marker_hits(cpp, _CPP_ONLY, skip_starts=keyword_identifiers(c)) > 0 else "c"


def detect(
    clean: CleanSource,
    hint: str | None = None,
    filename: str | None = None,
    *,
    deadline: Deadline | None = None,
) -> Detection:
    """Decide the language of `clean`.

    Raises `UNSUPPORTED_LANGUAGE` for an unknown hint or a snippet no grammar fits, and
    `LANGUAGE_AMBIGUOUS` (with `candidates`) when the tie-break cannot choose.
    """
    if hint and hint != "auto":
        if hint not in SUPPORTED_LANGUAGES:
            raise PipelineError("UNSUPPORTED_LANGUAGE", "HINT", supported=list(SUPPORTED_LANGUAGES))
        return Detection(hint, 1.0, "hint")

    deadline = deadline or Deadline()
    ext_language = _from_extension(filename)
    if ext_language == "c" and filename and filename.lower().endswith(".h"):
        c = parse(clean, "c", deadline=deadline, max_error_coverage=None)
        cpp = parse(clean, "cpp", deadline=deadline, max_error_coverage=None)
        if min(c.error_coverage, cpp.error_coverage) < 1 - MIN_SCORE:
            lang = _tiebreak_c_cpp(c, cpp)
            winner = cpp if lang == "cpp" else c
            return Detection(lang, 1 - winner.error_coverage, "extension", winner)
    elif ext_language is not None:
        return Detection(ext_language, 1.0, "extension")

    parsed = _score_all(clean, deadline)
    scores = {lang: 1.0 - p.error_coverage for lang, p in parsed.items()}
    ranked = sorted(scores, key=lambda lang: (-scores[lang], lang))
    best = ranked[0]
    if scores[best] < MIN_SCORE:
        raise _unsupported()
    tied = [lang for lang in ranked if scores[best] - scores[lang] < TIE_MARGIN]
    if len(tied) == 1:
        return Detection(best, scores[best], "score", parsed[best])

    if "c" in tied and "cpp" in tied:
        family = _tiebreak_c_cpp(parsed["c"], parsed["cpp"])
        tied = [family, *(lang for lang in tied if lang not in ("c", "cpp"))]
        if len(tied) == 1:
            return Detection(family, scores[family], "tiebreak", parsed[family])

    hits = {lang: marker_hits(parsed[lang]) for lang in tied}
    top = max(hits.values())
    leaders = [lang for lang in tied if hits[lang] == top] if top >= 1 else tied
    if len(leaders) > 1:
        # Equal evidence from markers: the grammar that leaves fewer error and missing nodes wins.
        broken = {lang: _broken_nodes(parsed[lang]) for lang in leaders}
        fewest = min(broken.values())
        leaders = [lang for lang in leaders if broken[lang] == fewest]
    if len(leaders) != 1:
        raise PipelineError("LANGUAGE_AMBIGUOUS", "TIE", candidates=sorted(tied))
    lang = leaders[0]
    return Detection(lang, scores[lang], "tiebreak", parsed[lang])


def _broken_nodes(parsed: Parsed) -> int:
    """Number of ERROR and MISSING nodes in the tree (iterative)."""
    if not parsed.root.has_error:
        return 0
    count = 0
    stack = [parsed.root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            count += 1
        elif node.has_error:
            stack.extend(node.children)
    return count


def _from_extension(filename: str | None) -> Language | None:
    if not filename:
        return None
    dot = filename.rfind(".")
    return _EXTENSIONS.get(filename[dot:].lower()) if dot >= 0 else None


__all__ = ["Detection", "detect", "keyword_identifiers", "marker_hits"]
