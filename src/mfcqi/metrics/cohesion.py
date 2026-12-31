"""
Lack of Cohesion of Methods (LCOM) metric implementation.
Based on CK metrics suite and research thresholds.
"""

import ast
from pathlib import Path
from typing import Any, Union, cast

from mfcqi.core.file_utils import get_python_files
from mfcqi.core.metric import Metric
from mfcqi.metrics.class_members import MethodNode, is_dunder, methods_of


class LackOfCohesionOfMethods(Metric):
    """Measures Lack of Cohesion of Methods (LCOM) using static analysis."""

    def extract(self, codebase: Path) -> float:
        """Extract average LCOM across all classes in the codebase."""
        if not codebase.exists() or not codebase.is_dir():
            return 0.0

        py_files = get_python_files(codebase)
        if not py_files:
            return 0.0

        class_lcom_scores = []

        for py_file in py_files:
            try:
                content = py_file.read_text(encoding="utf-8")
                tree = ast.parse(content)

                # Get LCOM for each class in this file
                file_lcom = self._analyze_file_cohesion(tree)
                class_lcom_scores.extend(file_lcom)

            except (SyntaxError, UnicodeDecodeError, Exception):
                continue

        if not class_lcom_scores:
            return 0.0

        # Return average LCOM across all classes
        return sum(class_lcom_scores) / len(class_lcom_scores)

    def _analyze_file_cohesion(self, tree: ast.AST) -> list[float]:
        """Analyze cohesion for every class in a file that has methods to relate.

        Classes with fewer than two such methods say nothing about cohesion. Averaging
        them in would let a few small classes hide an incohesive one.
        """
        scores = [
            self._calculate_class_lcom(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
        ]
        return [score for score in scores if score > 0]

    def _calculate_class_lcom(self, class_node: ast.ClassDef) -> float:
        """Calculate LCOM4: the number of unrelated groups of methods in a class.

        Methods are related if they use a common attribute or one calls the other. A
        method that uses nothing from the class is a group of its own. Left out are
        methods that cannot show cohesion either way: protocol methods, static and class
        methods, test cases, and trivial ones (accessors, constants, stubs).

        Returns 0.0 if fewer than two methods remain.
        """
        used_by_method: dict[str, set[str]] = {}
        used_by_trivial: dict[str, set[str]] = {}
        for method in methods_of(class_node):
            if is_dunder(method.name) or _is_static(method):
                continue
            used = self._get_method_instance_vars(method)
            if _is_trivial(method):
                used_by_trivial.setdefault(method.name, set()).update(used)
            else:
                # Same-named definitions (property getter and setter) are one member.
                used_by_method.setdefault(method.name, set()).update(used)

        if len(used_by_method) <= 1:
            return 0.0

        groups: list[set[str]] = []
        for name, used in used_by_method.items():
            # Its own name connects it to callers; an accessor stands for what it accesses.
            group = {name} | used
            for accessor in used & used_by_trivial.keys():
                group |= used_by_trivial[accessor]
            related = [other for other in groups if other & group]
            groups = [other for other in groups if not other & group]
            groups.append(group.union(*related))
        return float(len(groups))

    def _get_method_instance_vars(self, method_node: MethodNode) -> set[str]:
        """Get the names of instance attributes and methods used by a method."""
        return {
            node.attr
            for node in ast.walk(method_node)
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
        }

    def normalize(self, value: Union[float, dict[str, Any]]) -> float:
        """Normalize LCOM to [0,1] range where lower LCOM is better.
        Based on research thresholds:
        - LCOM4 = 1: Perfect cohesion (1.0)
        - LCOM4 = 2-3: Good cohesion (0.7-0.9)
        - LCOM4 = 4-6: Moderate cohesion (0.4-0.7)
        - LCOM4 > 6: Poor cohesion (0.0-0.4)
        """
        value = cast("float", value)  # This metric only returns float from extract()
        if value <= 1:
            return 1.0  # Perfect cohesion
        elif value <= 3:
            # Good: 1-3 maps to 1.0-0.7
            return 1.0 - ((value - 1) / 2) * 0.3
        elif value <= 6:
            # Moderate: 3-6 maps to 0.7-0.4
            return 0.7 - ((value - 3) / 3) * 0.3
        else:
            # Poor: 6+ maps to 0.4-0.0
            return max(0.0, 0.4 - ((value - 6) / 6) * 0.4)

    def get_weight(self) -> float:
        """Return evidence-based weight for cohesion.

        Weight: 0.50 (reduced from 0.65 based on weak empirical evidence)
        Justification:
        - LCOM is conceptually useful as SRP indicator
        - BUT meta-analyses show < 50% success in fault prediction
        - Li & Henry (1993) claimed correlation but no r-value published
        - Weaker evidence than CBO (r=0.42) or RFC (r=0.48)
        - Meta-studies found "no positive impact on fault proneness"
        - Weight 0.50 reflects mixed empirical support
        - Optional metric (only applied to OO code)
        """
        return 0.50

    def get_name(self) -> str:
        """Return the name of this metric."""
        return "Lack of Cohesion of Methods"


def _is_static(method: MethodNode) -> bool:
    """Whether a method is a staticmethod or classmethod."""
    return any(
        isinstance(decorator, ast.Name) and decorator.id in {"staticmethod", "classmethod"}
        for decorator in method.decorator_list
    )


def _is_trivial(method: MethodNode) -> bool:
    """Whether a method is a stub, returns a constant, or only gets or sets a value."""
    body = method.body[1:] if ast.get_docstring(method, clean=False) is not None else method.body
    if not body:
        return True
    if len(body) > 1:
        return False
    statement = body[0]
    if isinstance(statement, (ast.Pass, ast.Raise)):
        return True
    if isinstance(statement, (ast.Expr, ast.Return)):
        return statement.value is None or _is_simple_value(statement.value)
    if isinstance(statement, ast.Assign):
        return _is_simple_value(statement.value)
    return False


def _is_simple_value(node: ast.expr) -> bool:
    """Whether an expression is a constant, a name, or a plain attribute of self."""
    if isinstance(node, ast.UnaryOp):
        node = node.operand
    if isinstance(node, ast.Attribute):
        node = node.value
    return isinstance(node, (ast.Constant, ast.Name))
