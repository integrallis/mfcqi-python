"""Classification of class members shared by the object-oriented metrics."""

import ast
import re

MethodNode = ast.FunctionDef | ast.AsyncFunctionDef

_TEST_METHOD = re.compile(r"test($|_|[A-Z0-9])")


def methods_of(class_node: ast.ClassDef) -> list[MethodNode]:
    """Methods declared directly in a class, except test cases.

    Test cases are public and independent of each other by design, so counting them
    would report every test class as badly encapsulated and incohesive.
    """
    return [
        node
        for node in class_node.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not _TEST_METHOD.match(node.name)
    ]


def is_dunder(name: str) -> bool:
    """Whether a name is a protocol method such as ``__init__`` or ``__eq__``."""
    return name.startswith("__") and name.endswith("__")
