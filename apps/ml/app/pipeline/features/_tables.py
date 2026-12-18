"""Per-language node tables for FEATURE_SPEC v1 (FEATURE_ENGINEERING §3, as built).

Every definition that depends on a tree-sitter node type lives here, so the tables can be read
and reviewed in one place. Changing any entry changes feature values and therefore needs v2.
"""

from __future__ import annotations

from app.pipeline.parse import Language

#: Whole subtree is one token (same set as `normalize`, so `n_tokens` matches the hash tokens).
ATOMIC: frozenset[str] = frozenset(
    {
        "string",
        "string_literal",
        "raw_string_literal",
        "concatenated_string",
        "template_string",
        "system_lib_string",
        "char_literal",
    }
)
#: String literals reported by `n_string_literals` (an `#include <x>` path is not one).
STRING_LITERALS: frozenset[str] = frozenset(
    {"string", "string_literal", "raw_string_literal", "concatenated_string", "template_string"}
)
NUMBERS: frozenset[str] = frozenset({"number_literal", "integer", "float", "number"})

FUNCTION_NODES: dict[Language, frozenset[str]] = {
    "c": frozenset({"function_definition"}),
    "cpp": frozenset({"function_definition", "lambda_expression"}),
    "python": frozenset({"function_definition"}),
    "javascript": frozenset(
        {
            "function_declaration",
            "generator_function_declaration",
            "method_definition",
            "function_expression",
            "generator_function",
            "arrow_function",
        }
    ),
}
CALL_NODES: dict[Language, str] = {
    "c": "call_expression",
    "cpp": "call_expression",
    "python": "call",
    "javascript": "call_expression",
}

#: A node is a statement when its type ends in `_statement` (but not `compound_statement`), or is
#: listed here.
STATEMENT_EXTRA: dict[Language, frozenset[str]] = {
    "c": frozenset({"declaration"}),
    "cpp": frozenset({"declaration"}),
    "python": frozenset(),
    "javascript": frozenset({"lexical_declaration", "variable_declaration"}),
}
STATEMENT_EXCLUDED: frozenset[str] = frozenset({"compound_statement"})

#: Decision points for `cyclomatic` (1 + count). `case` and logical operators are handled in code.
DECISIONS: dict[Language, frozenset[str]] = {
    "c": frozenset(
        {
            "if_statement",
            "for_statement",
            "while_statement",
            "do_statement",
            "conditional_expression",
        }
    ),
    "cpp": frozenset(
        {
            "if_statement",
            "for_statement",
            "for_range_loop",
            "while_statement",
            "do_statement",
            "conditional_expression",
            "catch_clause",
        }
    ),
    "python": frozenset(
        {
            "if_statement",
            "elif_clause",
            "for_statement",
            "while_statement",
            "except_clause",
            "except_group_clause",
            "conditional_expression",
            "boolean_operator",
            "case_clause",
            "for_in_clause",
            "if_clause",
        }
    ),
    "javascript": frozenset(
        {
            "if_statement",
            "for_statement",
            "for_in_statement",
            "while_statement",
            "do_statement",
            "switch_case",
            "ternary_expression",
            "catch_clause",
        }
    ),
}
#: Binary operators that add a decision point (`binary_expression` in C, C++ and JavaScript).
LOGICAL_OPERATORS: dict[Language, frozenset[str]] = {
    "c": frozenset({"&&", "||"}),
    "cpp": frozenset({"&&", "||", "and", "or"}),
    "python": frozenset(),
    "javascript": frozenset({"&&", "||", "??"}),
}
BRANCHES: dict[Language, frozenset[str]] = {
    "c": frozenset({"if_statement", "conditional_expression"}),
    "cpp": frozenset({"if_statement", "conditional_expression"}),
    "python": frozenset({"if_statement", "elif_clause", "conditional_expression", "case_clause"}),
    "javascript": frozenset({"if_statement", "ternary_expression", "switch_case"}),
}
LOOPS: dict[Language, frozenset[str]] = {
    "c": frozenset({"for_statement", "while_statement", "do_statement"}),
    "cpp": frozenset({"for_statement", "for_range_loop", "while_statement", "do_statement"}),
    "python": frozenset({"for_statement", "while_statement"}),
    "javascript": frozenset(
        {"for_statement", "for_in_statement", "while_statement", "do_statement"}
    ),
}
#: Control structures that add one level to `max_nesting`. An `if` directly under an `else` is
#: the same level as the `if` it continues (see `complexity.py`).
NESTING: dict[Language, frozenset[str]] = {
    "c": frozenset(
        {"if_statement", "for_statement", "while_statement", "do_statement", "switch_statement"}
    ),
    "cpp": frozenset(
        {
            "if_statement",
            "for_statement",
            "for_range_loop",
            "while_statement",
            "do_statement",
            "switch_statement",
            "try_statement",
        }
    ),
    "python": frozenset(
        {
            "if_statement",
            "for_statement",
            "while_statement",
            "try_statement",
            "with_statement",
            "match_statement",
        }
    ),
    "javascript": frozenset(
        {
            "if_statement",
            "for_statement",
            "for_in_statement",
            "while_statement",
            "do_statement",
            "switch_statement",
            "try_statement",
        }
    ),
}

#: Halstead: a named leaf is an operand when its type is listed here or ends in `identifier`;
#: any other named leaf is an operator (type keywords such as `int`). An unnamed leaf (keyword or
#: symbol) is an operator unless it is a delimiter.
OPERAND_TYPES: dict[Language, frozenset[str]] = {
    "c": frozenset(
        {
            "number_literal",
            "char_literal",
            "string_literal",
            "concatenated_string",
            "system_lib_string",
            "raw_string_literal",
            "true",
            "false",
            "null",
        }
    ),
    "cpp": frozenset(
        {
            "number_literal",
            "char_literal",
            "string_literal",
            "concatenated_string",
            "system_lib_string",
            "raw_string_literal",
            "true",
            "false",
            "null",
            "nullptr",
            "this",
        }
    ),
    "python": frozenset(
        {"integer", "float", "string", "concatenated_string", "true", "false", "none", "ellipsis"}
    ),
    "javascript": frozenset(
        {
            "number",
            "string",
            "template_string",
            "regex_pattern",
            "regex_flags",
            "true",
            "false",
            "null",
            "undefined",
            "this",
            "super",
        }
    ),
}
HALSTEAD_DELIMITERS: dict[Language, frozenset[str]] = {
    "c": frozenset({";", ",", "(", ")", "{", "}", "[", "]", ":"}),
    "cpp": frozenset({";", ",", "(", ")", "{", "}", "[", "]", ":"}),
    "python": frozenset({",", "(", ")", "{", "}", "[", "]", ":"}),
    "javascript": frozenset({";", ",", "(", ")", "{", "}", "[", "]", ":"}),
}
