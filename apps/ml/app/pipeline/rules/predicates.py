"""Named predicates for checks a query cannot express (STATIC_ANALYSIS_DESIGN §2).

A predicate is a pure function of one match: no I/O, no state, no recursion over the tree. It reads
the captures and the file's `TreeIndex`; it never runs or evaluates any code (UCH-1).
"""

from __future__ import annotations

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

C_FUNCTIONS = frozenset({"function_definition"})
_JUMPS = frozenset({"return_statement", "break_statement", "continue_statement", "goto_statement"})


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
    return context.index.enclosing(node or context.anchor, C_FUNCTIONS)


def function_name(context: MatchContext, function: Node) -> str:
    declarator = function.child_by_field_name("declarator")
    for _ in range(8):  # a declarator chain is shallow: pointer_declarator > function_declarator
        if declarator is None:
            return ""
        if declarator.type in {"identifier", "field_identifier", "qualified_identifier"}:
            return context.text(declarator)
        declarator = declarator.child_by_field_name("declarator")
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


# ───────────────────────── C and C++ predicates ─────────────────────────

_FORMAT_WRAPPERS = frozenset({"_", "N_", "gettext", "tr", "L", "TEXT"})


def _is_format_literal(context: MatchContext, node: Node) -> bool:
    if is_literal(node):
        return True
    if node.type == "concatenated_string":
        return any(child.type == "string_literal" for child in node.children)
    if node.type == "call_expression":
        callee = node.child_by_field_name("function")
        arguments = node.child_by_field_name("arguments")
        first = arguments.named_child(0) if arguments is not None else None
        return (
            callee is not None
            and context.text(callee) in _FORMAT_WRAPPERS
            and first is not None
            and is_literal(first)
        )
    return False


def _is_printf_wrapper(function: Node) -> bool:
    """A function that takes `...` or a `va_list` forwards its caller's format on purpose."""
    for node in descendants(function):
        if node.type == "compound_statement":
            break
        if node.type == "variadic_parameter":
            return True
        if node.type == "type_identifier" and node.text == b"va_list":
            return True
    return False


@predicate("format-not-literal")
def format_not_literal(context: MatchContext) -> bool:
    """The format argument is not a literal (nor a literal wrapped in a macro like `_()`)."""
    node = context.first("arg")
    if node is None or _is_format_literal(context, node):
        return False
    function = enclosing_function(context)
    return not (node.type == "identifier" and function is not None and _is_printf_wrapper(function))


@predicate("dest-is-local-array")
def dest_is_local_array(context: MatchContext) -> bool:
    node = context.first("dst")
    function = enclosing_function(context)
    if node is None or function is None or node.type != "identifier":
        return False
    return context.text(node) in declared_names(function, "array")


_RELATIONAL = frozenset({"<", ">", "<=", ">="})


@predicate("size-unchecked")
def size_unchecked(context: MatchContext) -> bool:
    """The size is not a literal, not from `sizeof` and never compared in the function."""
    size = context.first("size")
    if size is None or is_literal(size):
        return False
    if size.type == "sizeof_expression" or any(
        node.type == "sizeof_expression" for node in descendants(size)
    ):
        return False
    function = enclosing_function(context)
    if function is None:
        return False
    text = context.text(size)
    for node in descendants(function):
        if node.type != "binary_expression":
            continue
        operator = node.child_by_field_name("operator")
        if operator is None or context.text(operator) not in _RELATIONAL:
            continue
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if (left is not None and context.text(left) == text) or (
            right is not None and context.text(right) == text
        ):
            return False
    return True


_SCAN_SPEC = re.compile(r"%(\*)?(\d+)?([mhlLqjzt]*)([sS]|\[)")


@predicate("scanf-unbounded-conversion")
def scanf_unbounded(context: MatchContext) -> bool:
    """A `%s` or `%[` conversion with no field width, not suppressed (`%*s`) and not `%ms`."""
    node = context.first("fmt")
    if node is None or node.type != "string_literal":
        return False
    for star, width, modifiers, _conversion in _SCAN_SPEC.findall(context.text(node)):
        if not star and not width and "m" not in modifiers:
            return True
    return False


@predicate("allocation-unchecked")
def allocation_unchecked(context: MatchContext) -> bool:
    """The allocated pointer never appears in a condition of the function (no NULL check)."""
    target = context.first("var")
    function = enclosing_function(context)
    if target is None or function is None:
        return False
    return context.text(target).lstrip("*") not in checked_texts(context, function)


@predicate("same-text")
def same_text(context: MatchContext) -> bool:
    left, right = context.first("lhs"), context.first("first")
    return left is not None and right is not None and context.text(left) == context.text(right)


@predicate("freed-again")
def freed_again(context: MatchContext) -> bool:
    """Earlier in the same block the same pointer was freed and not reassigned since."""
    pointer = context.first("ptr")
    if pointer is None:
        return False
    target = context.text(pointer)
    for sibling in _statement_siblings(context.anchor, "prev_sibling"):
        if is_free_of(context, sibling, target):
            return True
        if sibling.type in {"labeled_statement", "case_statement"} or assigns_to(
            context, sibling, target
        ):
            return False
    return False


_NON_USES = frozenset({"==", "!="})


def _is_null_test(context: MatchContext, node: Node) -> bool:
    parent = context.index.parent(node)
    if parent is None:
        return False
    if parent.type == "binary_expression":
        operator = parent.child_by_field_name("operator")
        return operator is not None and context.text(operator) in _NON_USES
    if parent.type == "unary_expression":
        return parent.children[0].type == "!"
    if parent.type != "parenthesized_expression":
        return False
    grandparent = context.index.parent(parent)
    return grandparent is not None and grandparent.type in {"if_statement", "while_statement"}


@predicate("used-after-free")
def used_after_free(context: MatchContext) -> bool | Node:
    """The freed pointer is read later in the same block, before any reassignment."""
    pointer = context.first("ptr")
    if pointer is None:
        return False
    target = context.text(pointer)
    for sibling in _statement_siblings(context.anchor, "next_sibling"):
        if sibling.type in {"labeled_statement", "case_statement"}:
            return False
        for node in (sibling, *descendants(sibling)):
            if node.type == "assignment_expression":
                left = node.child_by_field_name("left")
                if left is not None and context.text(left) == target:
                    return False
            if node.type == pointer.type and context.text(node) == target:
                if is_free_of(context, sibling, target) or _is_null_test(context, node):
                    continue
                parent = context.index.parent(node)
                if parent is not None and parent.type == "assignment_expression":
                    left = parent.child_by_field_name("left")
                    if left is not None and left.id == node.id:
                        continue
                return node
    return False


@predicate("sizeof-of-pointer")
def sizeof_of_pointer(context: MatchContext) -> bool:
    node = context.first("var")
    function = enclosing_function(context)
    if node is None or function is None:
        return False
    return context.text(node) in declared_names(function, "pointer")


@predicate("security-sensitive-function")
def security_sensitive_function(context: MatchContext) -> bool:
    function = enclosing_function(context)
    if function is None:
        return False
    words = split_words(function_name(context, function))
    return bool(words & {"key", "token", "nonce", "password", "passwd", "secret", "salt"})


_TERMINATORS = frozenset(
    {"break_statement", "return_statement", "continue_statement", "goto_statement"}
)


def _ends_in_jump(node: Node) -> bool:
    """Whether the last statement of a case (descending into `{ }` blocks) is a jump."""
    last: Node | None = node
    for _ in range(64):
        if last is None:
            return False
        if last.type in _TERMINATORS:
            return True
        if last.type != "compound_statement":
            return False
        last = last.named_children[-1] if last.named_child_count else None
    return False


@predicate("case-falls-through")
def case_falls_through(context: MatchContext) -> bool:
    """A case with statements that runs into the next case, with no comment between them."""
    case = context.anchor
    value = case.child_by_field_name("value")
    statements = [
        child
        for child in case.named_children
        if child.type != "comment" and (value is None or child.id != value.id)
    ]
    if not statements:
        return False
    following = case.next_sibling
    if following is None or following.type != "case_statement":
        return False  # the last case, or a comment sits between the cases
    last = statements[-1]
    if _ends_in_jump(last):
        return False
    text = context.text(last)
    return "fallthrough" not in text and "FALLTHROUGH" not in text


@predicate("statement-after-jump")
def statement_after_jump(context: MatchContext) -> bool | Node:
    """A statement follows `return`, `break`, `continue` or `goto` in the same block."""
    jump = context.anchor
    parent = context.index.parent(jump)
    if parent is None or parent.type not in {"compound_statement", "case_statement"}:
        return False
    following = next(_statement_siblings(jump, "next_sibling"), None)
    if following is None or not following.is_named:
        return False
    if following.type in {
        "labeled_statement",
        "case_statement",
        "ERROR",
    } or following.type.startswith("preproc"):
        return False
    return following


@predicate("new-without-delete")
def new_without_delete(context: MatchContext) -> bool:
    """A local `p = new T` in a function that never deletes and does not hand the pointer on."""
    function = enclosing_function(context)
    if function is None:
        return False
    parent = context.index.parent(context.anchor)
    if parent is None or parent.type not in {"init_declarator", "assignment_expression"}:
        return False
    if parent.type == "assignment_expression":
        left = parent.child_by_field_name("left")
        if (
            left is None
            or left.type != "identifier"
            or context.text(left) not in local_names(function)
        ):
            return False  # a member or element assignment hands the pointer to its owner
    return not any(node.type == "delete_expression" for node in descendants(function))
