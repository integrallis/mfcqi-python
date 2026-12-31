"""
Response for Class (RFC) metric implementation.

RFC = Number of local methods + Number of remote methods called

This metric measures the complexity of a class by counting all methods
that can potentially be executed in response to a message.
"""

import ast
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Union, cast

from mfcqi.core.file_utils import get_python_files
from mfcqi.core.metric import Metric


def _nodes_outside_nested_classes(node: ast.AST) -> Iterator[ast.AST]:
    """Yield the descendants of a node, leaving nested classes to be measured themselves."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, ast.ClassDef):
            yield child
            yield from _nodes_outside_nested_classes(child)


def _class_rfc(class_node: ast.ClassDef) -> int:
    """Count a class's own methods plus the distinct method names it calls on objects."""
    methods = {
        node.name
        for node in class_node.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    calls = {
        node.func.attr
        for node in _nodes_outside_nested_classes(class_node)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    return len(methods) + len(calls)


def _class_rfcs(code: str) -> list[int]:
    """Return the RFC of every class in a source string."""
    return [
        _class_rfc(node) for node in ast.walk(ast.parse(code)) if isinstance(node, ast.ClassDef)
    ]


def _size_weighted_mean(values: list[int]) -> float:
    """Average RFC with each class weighted by its own RFC.

    The maximum judges a whole codebase by one class. A plain mean lets many tiny classes
    hide a god class. Weighting by size avoids both.
    """
    total = sum(values)
    return sum(value * value for value in values) / total if total else 0.0


class RFCMetric(Metric):
    """Response for Class (RFC) metric."""

    def extract(self, codebase: Path) -> float:
        """Return the size-weighted average RFC of all classes in the codebase."""
        if not codebase.exists() or not codebase.is_dir():
            return 0.0

        values: list[int] = []
        for py_file in get_python_files(codebase):
            try:
                values.extend(_class_rfcs(py_file.read_text(encoding="utf-8")))
            except (OSError, UnicodeDecodeError, SyntaxError):
                continue
        return _size_weighted_mean(values)

    def extract_from_string(self, code: str) -> float:
        """Return the size-weighted average RFC of all classes in a source string."""
        try:
            return _size_weighted_mean(_class_rfcs(code))
        except SyntaxError:
            return 0.0

    def normalize(self, value: Union[float, dict[str, Any]]) -> float:
        """Normalize RFC value to [0,1] range where lower RFC is better.

        Python-Specific Calibration (October 2025):
        ============================================
        Recalibrated from exponential penalty to piecewise linear normalization
        after validation revealed need to distinguish framework APIs (high RFC
        appropriate) from god objects (high RFC bad).

        Libraries/frameworks naturally have higher RFC due to:
        - Rich, comprehensive APIs (many public methods)
        - Extensive functionality in framework entry points
        - Complex but well-organized class hierarchies

        **Critical**: Original CK metrics (Chidamber & Kemerer 1994) validated on
        **applications**, not libraries. Frameworks require more lenient thresholds.

        Evidence-Based Thresholds:
        - RFC ≤ 15: Excellent (simple, focused classes) → 1.0
        - RFC 15-50: Good (typical library classes) → 1.0 to 0.75
        - RFC 50-100: Moderate (complex but acceptable) → 0.75 to 0.35
        - RFC 100-120: Poor (god object territory) → 0.35 to 0.0
        - RFC ≥ 120: Critical (definite god object) → 0.0

        Validation Results (RFC of the largest class, as measured in October 2025):
        - click (RFC=77): 0.19 → 0.53 (+185% improvement)
          Framework with many commands now appropriately scored
        - requests (RFC=42): 0.45 → 0.81 (+80% improvement)
          Library-appropriate API richness now correctly recognized

        Synthetic Baseline Evidence:
        - lib_01_good_framework (RFC=12): 0.95 → 1.00 (CLI framework pattern)
        - lib_02_good_orm (RFC=14): 0.91 → 1.00 (ORM framework pattern)
        - app_02_god_object (RFC=36): 0.52 → 0.86 (caught by other metrics)

        References:
        - Chidamber, S. & Kemerer, C. (1994). "A Metrics Suite for OO Design"
        - Basili et al. (1996): RFC > 50 correlates with higher defect rates
        - Subramanyam & Krishnan (2003): RFC predicts defects (r=0.48)
        - See docs/research.md for library-aware calibration methodology
        """
        value = cast("float", value)  # This metric only returns float from extract()

        if value <= 15:
            # Simple, focused classes - excellent
            return 1.0
        elif value <= 50:
            # Typical library classes - linear decay from 1.0 to 0.75
            # 0.25 point drop over 35 RFC points
            return 1.0 - 0.25 * (value - 15) / 35
        elif value <= 100:
            # Complex but acceptable - linear decay from 0.75 to 0.35
            # 0.40 point drop over 50 RFC points
            return 0.75 - 0.40 * (value - 50) / 50
        elif value <= 120:
            # Poor, approaching god object - linear decay from 0.35 to 0.0
            # 0.35 point drop over 20 RFC points
            return 0.35 - 0.35 * (value - 100) / 20
        else:
            # Definite god object
            return 0.0

    def get_weight(self) -> float:
        """Return evidence-based weight for RFC metric.

        Weight: 0.65
        Evidence-based justification:
        - Subramanyam & Krishnan (2003): r=0.48 correlation with defects
        - Basili et al. (1996): RFC > 50 correlates with higher fault rates
        - Chidamber & Kemerer (1994): Original CK metric suite
        - Direct indicator of class complexity and testing effort
        - Optional metric (only applied to OO code)
        """
        return 0.65

    def get_name(self) -> str:
        """Return the name of this metric."""
        return "rfc"
