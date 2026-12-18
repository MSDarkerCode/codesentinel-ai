"""Named predicates for checks a query cannot express (STATIC_ANALYSIS_DESIGN §2).

A predicate is a pure function of one match: no I/O, no state, no recursion over the tree. It reads
the captures and the file's `TreeIndex`; it never runs or evaluates any code (UCH-1).
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from tree_sitter import Node

from app.pipeline.parse import Language
from app.pipeline.rules._index import TreeIndex


@dataclass(slots=True)
class MatchContext:
    language: Language
    source: bytes
    captures: dict[str, list[Node]]
    anchor: Node
    index: TreeIndex

    def text(self, node: Node) -> str:
        return self.source[node.start_byte : node.end_byte].decode("utf-8", "replace")

    def first(self, name: str) -> Node | None:
        nodes = self.captures.get(name)
        return nodes[0] if nodes else None


#: A predicate returns whether the match counts; it may return a node instead, which then becomes
#: the range of the hit (a use after a free is reported where the use is).
Predicate = Callable[[MatchContext], "bool | Node | None"]

PREDICATES: dict[str, Predicate] = {}


def predicate(name: str) -> Callable[[Predicate], Predicate]:
    def register(function: Predicate) -> Predicate:
        if name in PREDICATES:
            raise ValueError(f"predicate {name} is registered twice")
        PREDICATES[name] = function
        return function

    return register


_PLAIN_LITERALS = frozenset(
    {
        "string_literal",
        "char_literal",
        "number_literal",
        "raw_string_literal",
        "true",
        "false",
        "null",
        "nullptr",
        "integer",
        "float",
        "none",
        "number",
        "regex",
        "undefined",
    }
)
_PARTS = frozenset({"concatenated_string", "string", "template_string"})
_INTERPOLATIONS = frozenset({"interpolation", "template_substitution"})


def is_literal(node: Node) -> bool:
    """A literal value with nothing computed in it: `"ls"`, `42`, `"a" "b"`, `f"x"` without `{}`."""
    if node.type in _PLAIN_LITERALS:
        return True
    if node.type == "parenthesized_expression" and node.named_child_count == 1:
        inner = node.named_child(0)
        return inner is not None and is_literal(inner)
    if node.type in _PARTS:
        return not any(child.type in _INTERPOLATIONS for child in node.children) and all(
            child.type
            in _PLAIN_LITERALS | _PARTS | {"string_content", "string_start", "string_end"}
            or not child.is_named
            or child.type in {"escape_sequence", "string_fragment", "comment"}
            for child in node.children
        )
    return False


@predicate("arg-not-literal")
def arg_not_literal(context: MatchContext) -> bool:
    """The captured `@arg` is computed or comes from a variable, not a literal."""
    node = context.first("arg")
    return node is not None and not is_literal(node)


# ───────────────────────── shared helpers ─────────────────────────

#: Most nodes one predicate looks at (UCH-7): a pathological unit stops being searched.
MAX_WALK = 20_000

FUNCTION_TYPES: dict[str, frozenset[str]] = {
    "c": frozenset({"function_definition"}),
    "cpp": frozenset({"function_definition"}),
    "python": frozenset({"function_definition"}),
    "javascript": frozenset(
        {
            "function_declaration",
            "function_expression",
            "arrow_function",
            "method_definition",
            "generator_function_declaration",
            "generator_function",
        }
    ),
}
SECRET_WORDS = frozenset({"key", "token", "password", "passwd", "secret", "nonce", "salt", "otp"})


def descendants(node: Node, limit: int = MAX_WALK) -> Iterator[Node]:
    """Pre-order descendants of `node`, iterative and capped."""
    stack = list(reversed(node.children))
    seen = 0
    while stack and seen < limit:
        current = stack.pop()
        seen += 1
        yield current
        stack.extend(reversed(current.children))


def node_text(context: MatchContext, node: Node) -> str:
    return context.text(node)


def enclosing_function(context: MatchContext, node: Node | None = None) -> Node | None:
    return context.index.enclosing(node or context.anchor, FUNCTION_TYPES[context.language])


def function_name(context: MatchContext, function: Node) -> str:
    """Name of a function: its `name` field, a C declarator, or the variable it is bound to."""
    named = function.child_by_field_name("name")
    if named is not None:
        return context.text(named)
    declarator = function.child_by_field_name("declarator")
    for _ in range(8):  # a declarator chain is shallow: pointer_declarator > function_declarator
        if declarator is None:
            break
        if declarator.type in {"identifier", "field_identifier", "qualified_identifier"}:
            return context.text(declarator)
        declarator = declarator.child_by_field_name("declarator")
    parent = context.index.parent(function)  # `const f = () => {}` and `{ f: function () {} }`
    if parent is not None and parent.type in {
        "variable_declarator",
        "pair",
        "assignment_expression",
    }:
        key = parent.child_by_field_name("name") or parent.child_by_field_name("key")
        key = key or parent.child_by_field_name("left")
        return context.text(key) if key is not None else ""
    return ""


def declared_names(function: Node, shape: str) -> set[str]:
    """Names a function declares as `array` or `pointer` (its parameters and locals).

    `char buf[8]` is an array; `char *p` is a pointer; `char *names[4]` is an array of pointers.
    """
    names: set[str] = set()
    for node in descendants(function):
        if node.type not in {"array_declarator", "pointer_declarator"}:
            continue
        if (shape == "array") != (node.type == "array_declarator"):
            continue
        inner = node.child_by_field_name("declarator")
        if inner is not None and inner.type == "identifier":
            names.add(inner.text.decode("utf-8", "replace") if inner.text else "")
    return names


def local_names(function: Node) -> set[str]:
    """Names the function declares itself (parameters and locals), not members or globals."""
    names: set[str] = set()
    for node in descendants(function):
        if node.type not in {"declaration", "parameter_declaration"}:
            continue
        for declarator in node.children_by_field_name("declarator"):
            current: Node | None = declarator
            for _ in range(16):  # init_declarator > pointer_declarator > ... > identifier
                if current is None or current.type == "identifier":
                    break
                current = current.child_by_field_name("declarator")
            if current is not None and current.type == "identifier" and current.text:
                names.add(current.text.decode("utf-8", "replace"))
    return names


def checked_texts(context: MatchContext, function: Node) -> set[str]:
    """Source text of names and member paths read inside any condition of the function."""
    texts: set[str] = set()
    for node in descendants(function):
        if (
            node.type in {"if_statement", "while_statement", "do_statement", "for_statement"}
            or node.type == "conditional_expression"
        ):
            condition = node.child_by_field_name("condition")
        elif node.type == "call_expression":
            callee = node.child_by_field_name("function")
            condition = node.child_by_field_name("arguments")
            if callee is None or context.text(callee) not in {"assert", "BUG_ON", "WARN_ON"}:
                continue
        else:
            continue
        if condition is None:
            continue
        for inner in (condition, *descendants(condition)):
            if inner.type in {
                "identifier",
                "field_expression",
                "pointer_expression",
                "subscript_expression",
            }:
                texts.add(context.text(inner))
    return texts


def split_words(name: str) -> set[str]:
    """Lower-case words of `snake_case` and `camelCase` names."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return {word.lower() for word in re.split(r"[^A-Za-z0-9]+", spaced) if word}


def _statement_siblings(node: Node, step: str) -> Iterator[Node]:
    current = getattr(node, step)
    while current is not None:
        if current.type != "comment":
            yield current
        current = getattr(current, step)


def assigns_to(context: MatchContext, statement: Node, target: str) -> bool:
    """Whether the statement assigns to `target` (or redeclares it) anywhere inside."""
    for node in (statement, *descendants(statement)):
        if node.type == "assignment_expression":
            left = node.child_by_field_name("left")
            if left is not None and context.text(left) == target:
                return True
        elif node.type == "init_declarator":
            left = node.child_by_field_name("declarator")
            if left is not None and context.text(left).lstrip("*") == target:
                return True
    return False


def is_free_of(context: MatchContext, statement: Node, target: str) -> bool:
    if statement.type != "expression_statement":
        return False
    call = statement.named_child(0)
    if call is None or call.type != "call_expression":
        return False
    callee = call.child_by_field_name("function")
    arguments = call.child_by_field_name("arguments")
    if callee is None or arguments is None or context.text(callee) != "free":
        return False
    first = arguments.named_child(0)
    return first is not None and context.text(first) == target


@predicate("statement-after-jump")
def statement_after_jump(context: MatchContext) -> bool | Node:
    """A statement follows a `return`, `raise`, `throw`, `break`, `continue` or `goto`."""
    jump = context.anchor
    parent = context.index.parent(jump)
    if parent is None or parent.type not in {
        "compound_statement",
        "case_statement",
        "block",
        "statement_block",
    }:
        return False
    following = next(_statement_siblings(jump, "next_sibling"), None)
    if following is None or not following.is_named:
        return False
    if following.type in {
        "labeled_statement",
        "case_statement",
        "ERROR",
        "function_declaration",  # hoisted, so reachable after a return
        "generator_function_declaration",
    } or following.type.startswith("preproc"):
        return False
    return following


@predicate("secret-context")
def secret_context(context: MatchContext) -> bool:
    """The call sits in a function, or in an assignment, whose name speaks of keys or secrets."""
    function = enclosing_function(context)
    words = split_words(function_name(context, function)) if function is not None else set()
    for ancestor in itertools.islice(context.index.ancestors(context.anchor), 8):
        if function is not None and ancestor.id == function.id:
            break
        if ancestor.type in {"assignment", "variable_declarator", "assignment_expression"}:
            target = ancestor.child_by_field_name("left") or ancestor.child_by_field_name("name")
            if target is not None:
                words |= split_words(context.text(target))
            break
    return bool(words & SECRET_WORDS)


_SECRET_NAMES = frozenset({"password", "passwd", "secret", "token", "apikey"})
_NOT_SECRET_NAMES = frozenset(
    {"url", "uri", "path", "file", "name", "prompt", "label", "header", "env", "type", "endpoint"}
    | {"field", "format", "regex", "pattern", "help", "message", "hint", "placeholder", "prefix"}
)
_SECRET_MIN_LENGTH = 16


def string_content(context: MatchContext, node: Node) -> str:
    """The text of a plain string literal without its quotes (Python and JavaScript)."""
    parts = [
        context.text(child)
        for child in node.children
        if child.type in {"string_content", "string_fragment"}
    ]
    return "".join(parts)


def has_interpolation(node: Node) -> bool:
    return any(child.type in {"interpolation", "template_substitution"} for child in node.children)


@predicate("secret-like-assignment")
def secret_like_assignment(context: MatchContext) -> bool:
    """A secret-named variable set to a long literal without spaces, not read from anywhere."""
    name, value = context.first("name"), context.first("value")
    if name is None or value is None or value.type != "string" or has_interpolation(value):
        return False
    words = split_words(context.text(name))
    named_secret = (
        bool(words & _SECRET_NAMES) or {"api", "key"} <= words or {"private", "key"} <= words
    )
    if not named_secret or words & _NOT_SECRET_NAMES:
        return False
    content = string_content(context, value)
    return len(content) >= _SECRET_MIN_LENGTH and not any(c.isspace() for c in content)
