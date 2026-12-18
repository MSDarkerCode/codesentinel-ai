"""Predicates of the Python rule pack (STATIC_ANALYSIS_DESIGN §2)."""

from __future__ import annotations

import itertools

from tree_sitter import Node

from app.pipeline.rules.predicates import (
    MatchContext,
    descendants,
    enclosing_function,
    function_name,
    is_literal,
    predicate,
    split_words,
)

_STRINGS = frozenset({"string", "concatenated_string"})
_NORMALIZERS = frozenset(
    {
        "normpath",
        "realpath",
        "abspath",
        "resolve",
        "commonpath",
        "commonprefix",
        "is_relative_to",
        "secure_filename",
        "basename",
    }
)
_PASSWORD_WORDS = frozenset({"password", "passwd", "pwd", "token", "secret", "credential"})
_AUTH_WORDS = frozenset(
    {
        "auth",
        "authenticated",
        "authorized",
        "authorised",
        "permission",
        "permissions",
        "admin",
        "superuser",
        "staff",
        "role",
        "roles",
        "access",
        "login",
        "logged",
    }
)
_SECRET_NAMES = frozenset({"password", "passwd", "secret", "token", "apikey"})
_NOT_SECRET_NAMES = frozenset(
    {"url", "uri", "path", "file", "name", "prompt", "label", "header", "env", "type", "endpoint"}
    | {"field", "format", "regex", "pattern", "help", "message", "hint", "placeholder", "prefix"}
)
_SECRET_MIN_LENGTH = 16


def _has_interpolation(node: Node) -> bool:
    return any(child.type == "interpolation" for child in node.children)


def _string_content(context: MatchContext, node: Node) -> str:
    return "".join(context.text(child) for child in node.children if child.type == "string_content")


@predicate("sql-built-string")
def sql_built_string(context: MatchContext) -> bool:
    """The query is an f-string, a `%` or `+` of a string and a value, or `"...".format(...)`."""
    node = context.first("arg")
    if node is None:
        return False
    if node.type == "string":
        return _has_interpolation(node)
    if node.type == "binary_operator":
        operator = node.child_by_field_name("operator")
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if operator is None or left is None or right is None:
            return False
        if context.text(operator) not in {"%", "+"}:
            return False
        has_text = left.type in _STRINGS or right.type in _STRINGS
        return has_text and not (is_literal(left) and is_literal(right))
    if node.type == "call":
        callee = node.child_by_field_name("function")
        if callee is None or callee.type != "attribute":
            return False
        target = callee.child_by_field_name("object")
        method = callee.child_by_field_name("attribute")
        return (
            target is not None
            and method is not None
            and target.type in _STRINGS
            and context.text(method) == "format"
        )
    return False


@predicate("yaml-loader-not-safe")
def yaml_loader_not_safe(context: MatchContext) -> bool:
    """`yaml.load` without a Safe loader, or any `unsafe_load`."""
    function = context.first("fn")
    arguments = context.first("args")
    if function is None or arguments is None:
        return False
    if context.text(function).startswith("unsafe"):
        return True
    return not any("Safe" in context.text(argument) for argument in arguments.named_children[1:])


def _parameter_names(context: MatchContext, function: Node) -> set[str]:
    parameters = function.child_by_field_name("parameters")
    names: set[str] = set()
    if parameters is None:
        return names
    for parameter in parameters.named_children:
        target = parameter
        if parameter.type != "identifier":
            target = parameter.child_by_field_name("name") or parameter.named_children[0]
        if target.type == "identifier":
            names.add(context.text(target))
    return names - {"self", "cls"}


@predicate("path-built-from-parameters")
def path_built_from_parameters(context: MatchContext) -> bool:
    """A path expression that mixes in a parameter, in a function that never normalises paths."""
    node = context.first("arg")
    function = enclosing_function(context)
    if node is None or function is None or is_literal(node) or node.type == "identifier":
        return False
    built = node.type in {"binary_operator", "call"} or (
        node.type == "string" and _has_interpolation(node)
    )
    if not built:
        return False
    parameters = _parameter_names(context, function)
    used = {context.text(n) for n in (node, *descendants(node)) if n.type == "identifier"}
    if not used & parameters:
        return False
    for inner in descendants(function):
        if inner.type in {"identifier", "attribute"} and context.text(inner).rsplit(".", 1)[-1] in (
            _NORMALIZERS
        ):
            return False
    return True


@predicate("password-context")
def password_context(context: MatchContext) -> bool:
    """The hash call sits in a function that handles a password or token."""
    function = enclosing_function(context)
    words = split_words(function_name(context, function)) if function is not None else set()
    if function is not None:
        words |= {w for n in _parameter_names(context, function) for w in split_words(n)}
    words |= {
        word
        for node in descendants(context.anchor)
        if node.type == "identifier"
        for word in split_words(context.text(node))
    }
    return bool(words & _PASSWORD_WORDS)


@predicate("secret-like-assignment")
def secret_like_assignment(context: MatchContext) -> bool:
    """A secret-named variable set to a long literal without spaces, not read from anywhere."""
    name, value = context.first("name"), context.first("value")
    if name is None or value is None or value.type != "string" or _has_interpolation(value):
        return False
    words = split_words(context.text(name))
    named_secret = (
        bool(words & _SECRET_NAMES) or {"api", "key"} <= words or {"private", "key"} <= words
    )
    if not named_secret or words & _NOT_SECRET_NAMES:
        return False
    content = _string_content(context, value)
    return len(content) >= _SECRET_MIN_LENGTH and not any(c.isspace() for c in content)


@predicate("assert-checks-authorization")
def assert_checks_authorization(context: MatchContext) -> bool:
    words = {
        word
        for node in descendants(context.anchor)
        if node.type in {"identifier", "attribute"}
        for word in split_words(context.text(node))
    }
    return bool(words & _AUTH_WORDS)


@predicate("bare-except")
def bare_except(context: MatchContext) -> bool:
    """`except:` or `except BaseException:` (with or without `as name`)."""
    named = [child for child in context.anchor.named_children if child.type != "comment"]
    first = named[0] if named else None
    if first is None or first.type == "block":
        return True
    caught = first.named_child(0) if first.type == "as_pattern" else first
    return caught is not None and context.text(caught) == "BaseException"


@predicate("is-literal-compare")
def is_literal_compare(context: MatchContext) -> bool:
    """`x is "text"` or `x is 3`: identity of a literal depends on the interpreter."""
    children = context.anchor.children
    for current, following in itertools.pairwise(children):
        if current.type in {"is", "is not"} and following.type in {
            "string",
            "concatenated_string",
            "integer",
            "float",
        }:
            return True
    return False


@predicate("open-not-managed")
def open_not_managed(context: MatchContext) -> bool:
    """`open()` outside `with`, not closed, returned or handed to another owner."""
    function = enclosing_function(context)
    scope = function if function is not None else context.index.nodes[0]
    for ancestor in context.index.ancestors(context.anchor):
        if function is not None and ancestor.id == function.id:
            break
        if ancestor.type in {"with_item", "with_clause", "with_statement"}:
            return False
    parent = context.index.parent(context.anchor)
    if parent is None:
        return True
    if parent.type in {"return_statement", "yield", "await", "argument_list", "keyword_argument"}:
        return False
    if parent.type == "assignment":
        target = parent.child_by_field_name("left")
        if target is None or target.type != "identifier":
            return False  # `self.fh = open(...)`: the object owns it
        closer = f"{context.text(target)}.close"
        return not any(
            node.type == "attribute" and context.text(node) == closer for node in descendants(scope)
        )
    return True
