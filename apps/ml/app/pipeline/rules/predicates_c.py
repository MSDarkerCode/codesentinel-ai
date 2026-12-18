"""Predicates of the C and C++ rule packs (STATIC_ANALYSIS_DESIGN §2)."""

from __future__ import annotations

import re

from tree_sitter import Node

from app.pipeline.rules.predicates import (
    MatchContext,
    _statement_siblings,
    assigns_to,
    checked_texts,
    declared_names,
    descendants,
    enclosing_function,
    function_name,
    is_free_of,
    is_literal,
    local_names,
    predicate,
    split_words,
)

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
