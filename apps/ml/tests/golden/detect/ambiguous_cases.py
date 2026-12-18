"""Snippets valid in several supported languages with no distinguishing real code token.

They are not in the accuracy sets: no detector can label them from the text alone. The contract is
only that detection never crashes and never claims a language that cannot parse them.
"""

CASES = {
    "numbers = list(map(int, input().split()))\nprint(max(numbers))\n": {"python", "javascript"},
    "switch (k) {\n  case 1:\n    break;\n  default:\n    break;\n}\n": {"c", "cpp", "javascript"},
    "try {\n  run();\n} catch (e) {\n  console.error(e);\n}\n": {"cpp", "javascript"},
    "new Foo().bar().baz();\n": {"cpp", "javascript"},
}
