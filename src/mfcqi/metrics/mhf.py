"""
Method Hiding Factor (MHF) metric implementation.

MHF = Number of private methods / Total number of methods, over all classes together,
as defined by the MOOD metrics suite (Brito e Abreu & Carapuca, 1994).
"""

import ast
from pathlib import Path
from typing import Any, Union, cast

from mfcqi.core.file_utils import get_python_files
from mfcqi.core.metric import Metric
from mfcqi.metrics.class_members import is_dunder, methods_of

# Lower end of the 8-25% range suggested for MHF; hiding more earns nothing extra.
TARGET_MHF = 0.08

# Score when nothing is hidden. Small, well-designed classes often have only public
# methods, so this is weak evidence of a problem, not a failure.
ALL_PUBLIC_SCORE = 0.7


class MHFMetric(Metric):
    """Method Hiding Factor (MHF) metric."""

    def extract(self, codebase: Path) -> float:
        """Extract the share of private methods across all classes in the codebase."""
        if not codebase.exists() or not codebase.is_dir():
            return 0.0

        private = total = 0
        for py_file in get_python_files(codebase):
            try:
                file_private, file_total = self._count_methods(py_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, SyntaxError):
                continue
            private += file_private
            total += file_total
        return private / total if total else 0.0

    def extract_from_string(self, code: str) -> float:
        """Extract the share of private methods across all classes in a code string."""
        try:
            private, total = self._count_methods(code)
        except SyntaxError:
            return 0.0
        return private / total if total else 0.0

    @staticmethod
    def _count_methods(code: str) -> tuple[int, int]:
        """Return the number of private methods and of all methods.

        Private means a leading underscore, except protocol methods like ``__init__``.
        """
        names = [
            method.name
            for node in ast.walk(ast.parse(code))
            if isinstance(node, ast.ClassDef)
            for method in methods_of(node)
        ]
        private = sum(name.startswith("_") and not is_dunder(name) for name in names)
        return private, len(names)

    def normalize(self, value: Union[float, dict[str, Any]]) -> float:
        """Normalize MHF: 0.7 when nothing is hidden, rising to 1.0 at the target."""
        value = cast("float", value)  # This metric only returns float from extract()
        return ALL_PUBLIC_SCORE + (1.0 - ALL_PUBLIC_SCORE) * min(1.0, value / TARGET_MHF)

    def get_weight(self) -> float:
        """Return evidence-based weight for MHF metric.

        Weight: 0.55 (REDUCED from literature weight 0.70)
        Evidence-based justification:
        - Literature: Encapsulation studies show correlation with defect prevention
        - BUT Python has no true private methods (only `_name` convention)
        - Dynamic reflection/introspection intentionally bypass encapsulation
        - Measures intent (naming convention) not enforcement
        - Reduced weight reflects Python-specific limitations
        - Optional metric (only applied to OO code)
        """
        return 0.55

    def get_name(self) -> str:
        """Return the name of this metric."""
        return "mhf"
