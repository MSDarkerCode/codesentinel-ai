"""Risky-API features 28-35, matched against `api_lists.v1.json` (FEATURE_ENGINEERING §3.1).

A call matches by callee name only (no data flow): `os.system` by its last two names, `eval` as a
bare call. The argument checks are the ones in the spec: a non-literal format string, a non-literal
path, `shell=True`, a string built by concatenation, `%`, `.format`, an f-string or a template
literal flowing straight into a SQL sink.
"""

from __future__ import annotations

from tree_sitter import Node

from app.pipeline.features._api import API, matches
from app.pipeline.features._ast import Callee, callee, named_args, text
from app.pipeline.features._tables import CALL_NODES
from app.pipeline.features._view import UnitView
from app.pipeline.parse import Language

NAME = "risky_api"
FEATURES = (
    "api_copy",
    "api_format",
    "api_exec",
    "api_deserialize",
    "api_sql_concat",
    "api_file",
    "api_random",
    "api_html_sink",
)

_LITERAL_STRINGS = frozenset({"string_literal", "raw_string_literal"})
_HTML_ASSIGNED = frozenset({"innerHTML", "outerHTML"})


def _is_literal_string(node: Node) -> bool:
    """A string whose value is fixed in the source (no interpolation, no concatenated parts)."""
    kind = node.type
    if kind in _LITERAL_STRINGS:
        return True
    if kind == "concatenated_string":
        return all(_is_literal_string(child) for child in node.named_children)
    if kind == "string":
        return not any(child.type == "interpolation" for child in node.children)
    if kind == "template_string":
        return not any(child.type == "template_substitution" for child in node.children)
    return False


def _keyword(source: bytes, call: Node, name: str) -> Node | None:
    for argument in named_args(call):
        if (
            argument.type == "keyword_argument"
            and text(source, argument.child_by_field_name("name")) == name
        ):
            return argument.child_by_field_name("value")
    return None


def _entries(table: dict[str, tuple[str, ...]], language: Language) -> tuple[str, ...]:
    key = "c" if language == "cpp" else language
    return table.get(key, ())


def _exec(view: UnitView, call: Node, target: Callee) -> bool:
    for entry in _entries(API.exec_, view.language):
        if entry.endswith("(string)"):
            name = entry.removesuffix("(string)")
            first = named_args(call)[:1]
            if matches(target, name) and first and first[0].type in {"string", "template_string"}:
                return True
        elif matches(target, entry):
            if entry.startswith("subprocess."):
                value = _keyword(view.source, call, "shell")
                if value is None or value.type != "true":
                    continue
            return True
    return False


def _deserialize(view: UnitView, call: Node, target: Callee) -> bool:
    for entry in _entries(API.deserialize, view.language):
        if not matches(target, entry, any_receiver=view.language == "javascript"):
            continue
        if entry == "yaml.load":
            loader = _keyword(view.source, call, "Loader")
            args = named_args(call)
            if loader is None and len(args) > 1 and args[1].type != "keyword_argument":
                loader = args[1]
            if loader is not None and text(view.source, loader).endswith("SafeLoader"):
                continue
        return True
    return False


def _dynamic_sql(view: UnitView, argument: Node) -> bool:
    kind = argument.type
    if kind in {"binary_operator", "binary_expression"}:
        operator = argument.child_by_field_name("operator")
        if operator is not None and operator.type in {"+", "%"}:
            sides = (argument.child_by_field_name("left"), argument.child_by_field_name("right"))
            return not all(side is not None and _is_literal_string(side) for side in sides)
        return False
    if kind in {"string", "template_string"}:
        return not _is_literal_string(argument)
    if kind == "call":  # "...".format(x)
        function = argument.child_by_field_name("function")
        return (
            function is not None
            and function.type == "attribute"
            and text(view.source, function.child_by_field_name("attribute")) == "format"
            and bool(named_args(argument))
        )
    return False


def _calls(view: UnitView) -> dict[str, int]:
    language = view.language
    counts = dict.fromkeys(FEATURES, 0)
    call_type = CALL_NODES[language]
    for node in view.nodes:
        kind = node.type
        if kind == call_type:
            target = callee(view.source, node)
            if target is None:
                continue
            args = named_args(node)
            first = args[0] if args else None
            if language in {"c", "cpp"}:
                counts["api_copy"] += target.bare and target.last in API.copy
                index = API.format_arg_index.get(target.last)
                if target.bare and index is not None and len(args) > index:
                    counts["api_format"] += not _is_literal_string(args[index])
            counts["api_exec"] += _exec(view, node, target)
            counts["api_deserialize"] += _deserialize(view, node, target)
            if language in {"python", "javascript"} and target.last in API.sql_sinks:
                counts["api_sql_concat"] += first is not None and _dynamic_sql(view, first)
            if first is not None and first.type != "keyword_argument":
                opens = any(matches(target, entry) for entry in _entries(API.file_open, language))
                counts["api_file"] += opens and not _is_literal_string(first)
            counts["api_random"] += any(matches(target, entry) for entry in API.random)
            if language == "javascript":
                counts["api_html_sink"] += any(
                    matches(target, entry, any_receiver=entry == "insertAdjacentHTML")
                    for entry in API.html_sinks
                    if entry in {"document.write", "insertAdjacentHTML"}
                )
        elif kind == "new_expression" and language == "javascript":
            constructor = node.child_by_field_name("constructor")
            counts["api_exec"] += (
                constructor is not None
                and constructor.type == "identifier"
                and text(view.source, constructor) == "Function"
            )
        elif kind == "assignment_expression" and language == "javascript":
            left = node.child_by_field_name("left")
            if left is not None and left.type == "member_expression":
                prop = text(view.source, left.child_by_field_name("property"))
                counts["api_html_sink"] += prop in _HTML_ASSIGNED
        elif kind in {"jsx_attribute", "pair"} and language == "javascript":
            name = (
                node.named_child(0) if kind == "jsx_attribute" else node.child_by_field_name("key")
            )
            counts["api_html_sink"] += text(view.source, name) == "dangerouslySetInnerHTML"
    return counts


def compute(view: UnitView) -> dict[str, float]:
    return {name: float(count) for name, count in _calls(view).items()}
