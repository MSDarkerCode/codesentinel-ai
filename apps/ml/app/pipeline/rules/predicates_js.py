"""Predicates of the JavaScript rule pack (STATIC_ANALYSIS_DESIGN §2)."""

from __future__ import annotations

import re

from tree_sitter import Node

from app.pipeline.rules.predicates import (
    MatchContext,
    descendants,
    enclosing_function,
    has_interpolation,
    is_literal,
    predicate,
)

_TEXT = frozenset({"string", "template_string"})
_SANITIZER = re.compile(r"sanitiz|purif|escape", re.IGNORECASE)
_REQUEST_PREFIXES = ("req.", "request.", "ctx.request.", "ctx.query", "ctx.params")
_NORMALIZERS = frozenset({"normalize", "resolve", "realpath", "basename", "startsWith"})
_PROTOTYPE_GUARDS = ("__proto__", "hasOwnProperty", "hasOwn(", "Object.create(null)")
_INDEX_NAMES = frozenset({"i", "j", "k", "n", "idx", "index", "pos", "position"})
_NESTED_QUANTIFIER = re.compile(r"\([^()]*[+*][^()]*\)[+*]")


def _is_built(node: Node) -> bool:
    """A template with `${}` or a `+` joining a string and something else."""
    if node.type == "template_string":
        return has_interpolation(node)
    if node.type != "binary_expression":
        return False
    operator = node.child_by_field_name("operator")
    left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
    if operator is None or left is None or right is None or operator.type != "+":
        return False
    return (left.type in _TEXT or right.type in _TEXT) and not (
        is_literal(left) and is_literal(right)
    )


@predicate("built-string")
def built_string(context: MatchContext) -> bool:
    """The argument is a string assembled from values (`${x}` or `"..." + x`)."""
    node = context.first("arg")
    return node is not None and _is_built(node)


@predicate("html-not-sanitized")
def html_not_sanitized(context: MatchContext) -> bool:
    """A non-literal HTML value that does not pass through a sanitiser or escaper call."""
    node = context.first("arg")
    if node is None or is_literal(node):
        return False
    if node.type == "call_expression":
        callee = node.child_by_field_name("function")
        if callee is not None and _SANITIZER.search(context.text(callee)):
            return False
    return True


def _parameter_names(context: MatchContext, function: Node) -> set[str]:
    names: set[str] = set()
    single = function.child_by_field_name("parameter")
    if single is not None:
        names.add(context.text(single))
    parameters = function.child_by_field_name("parameters")
    if parameters is not None:
        for parameter in parameters.named_children:
            target = parameter.child_by_field_name("left") or parameter
            if target.type == "identifier":
                names.add(context.text(target))
    return names


def _first_parameter(context: MatchContext, function: Node) -> str | None:
    single = function.child_by_field_name("parameter")
    parameters = function.child_by_field_name("parameters")
    first = single or (
        parameters.named_children[0] if parameters and parameters.named_children else None
    )
    return context.text(first) if first is not None and first.type == "identifier" else None


@predicate("path-from-input")
def path_from_input(context: MatchContext) -> bool:
    """A path from a parameter or a request value, in a function that never normalises paths."""
    node = context.first("arg")
    function = enclosing_function(context)
    if node is None or function is None or is_literal(node):
        return False
    parameters = _parameter_names(context, function)
    from_request = any(
        context.text(inner).startswith(_REQUEST_PREFIXES)
        for inner in (node, *descendants(node))
        if inner.type == "member_expression"
    )
    built = node.type in {"call_expression", "binary_expression"} or _is_built(node)
    uses_parameter = built and any(
        inner.type == "identifier" and context.text(inner) in parameters
        for inner in (node, *descendants(node))
    )
    if not (from_request or uses_parameter):
        return False
    return not any(
        inner.type in {"identifier", "property_identifier"} and context.text(inner) in _NORMALIZERS
        for inner in descendants(function)
    )


@predicate("computed-key-from-loop")
def computed_key_from_loop(context: MatchContext) -> bool:
    """`target[key] = ...` where `key` walks another object's keys, with no `__proto__` guard."""
    key = context.first("key")
    function = enclosing_function(context)
    if key is None:
        return False
    name = context.text(key)
    from_loop = False
    for ancestor in context.index.ancestors(context.anchor):
        if function is not None and ancestor.id == function.id:
            callee = context.index.parent(ancestor)
            from_loop = from_loop or (
                name == _first_parameter(context, ancestor)
                and callee is not None
                and callee.type == "arguments"
                and _is_iteration_call(context, callee)
            )
            break
        if ancestor.type == "for_in_statement":
            left = ancestor.child_by_field_name("left")
            from_loop = from_loop or (left is not None and name in context.text(left).split())
    if not from_loop:
        return False
    scope = function if function is not None else context.index.nodes[0]
    text = context.text(scope)
    return not any(guard in text for guard in _PROTOTYPE_GUARDS)


def _is_iteration_call(context: MatchContext, arguments: Node) -> bool:
    call = context.index.parent(arguments)
    callee = call.child_by_field_name("function") if call is not None else None
    method = callee.child_by_field_name("property") if callee is not None else None
    return method is not None and context.text(method) in {"forEach", "reduce", "map"}


@predicate("regex-nested-quantifier")
def regex_nested_quantifier(context: MatchContext) -> bool:
    pattern = context.first("pat")
    return pattern is not None and _NESTED_QUANTIFIER.search(context.text(pattern)) is not None


@predicate("request-derived")
def request_derived(context: MatchContext) -> bool:
    node = context.first("arg")
    if node is None:
        return False
    return any(
        context.text(inner).startswith(_REQUEST_PREFIXES)
        for inner in (node, *descendants(node))
        if inner.type == "member_expression"
    )


_LOOSE = frozenset({"==", "!="})


def _loose_comparisons(context: MatchContext, root: Node) -> int:
    count = 0
    for node in (root, *descendants(root)):
        if node.type != "binary_expression":
            continue
        operator = node.child_by_field_name("operator")
        right = node.child_by_field_name("right")
        if (
            operator is not None
            and operator.type in _LOOSE
            and (right is None or right.type not in {"null", "undefined"})
        ):
            count += 1
    return count


@predicate("loose-null-mixed")
def loose_null_mixed(context: MatchContext) -> bool:
    """`x == null` joined with `&&` or `||` to another loose `==` or `!=` comparison."""
    top = context.anchor
    while True:
        parent = context.index.parent(top)
        if parent is None:
            break
        if parent.type == "parenthesized_expression":
            top = parent
            continue
        if parent.type != "binary_expression":
            break
        operator = parent.child_by_field_name("operator")
        if operator is None or operator.type not in {"&&", "||"}:
            break
        top = parent
    return _loose_comparisons(context, top) > 0


@predicate("unhandled-promise")
def unhandled_promise(context: MatchContext) -> bool:
    """A promise started in a statement of its own, with no `await`, `.catch` or return."""
    then = context.first("then")
    if then is not None:
        statement = context.index.parent(context.anchor)
        text = context.text(statement) if statement is not None else ""
        arguments = context.anchor.child_by_field_name("arguments")
        has_rejection_handler = arguments is not None and arguments.named_child_count >= 2
        return ".catch(" not in text and not has_rejection_handler
    callee = context.first("callee")
    return callee is not None and context.text(callee) in _async_function_names(context)


def _async_function_names(context: MatchContext) -> set[str]:
    names: set[str] = set()
    for node in descendants(context.index.nodes[0]):
        if node.type not in {"function_declaration", "generator_function_declaration"}:
            continue
        name = node.child_by_field_name("name")
        if name is not None and any(child.type == "async" for child in node.children):
            names.add(context.text(name))
    return names


@predicate("empty-catch-block")
def empty_catch_block(context: MatchContext) -> bool:
    """A catch block with nothing in it (a comment counts as a statement of intent)."""
    body = context.anchor.child_by_field_name("body")
    return body is not None and body.named_child_count == 0


@predicate("array-index-like")
def array_index_like(context: MatchContext) -> bool:
    """`delete a[i]` where the index is a number or an index-like name, not a property key."""
    node = context.first("idx")
    if node is None:
        return False
    if node.type == "number":
        return True
    return node.type == "identifier" and (
        context.text(node) in _INDEX_NAMES or "index" in context.text(node).lower()
    )
