"""
Built-in AST detector for production code smells.

Detects the classic smells without external tools, using the same smell types
and thresholds as the Java edition's ``JavaSmellDetector``:

- Long Method: body of 45+ lines (docstring excluded)
- Long Parameter List: more than 5 parameters (``self``/``cls`` excluded)
- God Class: more than 20 methods or 15 fields
- Deep Inheritance: 4+ levels within one file
- High Coupling: more than 10 distinct project-level names referenced
"""

import ast
from pathlib import Path

from mfcqi.core.file_utils import get_python_files
from mfcqi.metrics.coupling import CouplingBetweenObjects
from mfcqi.metrics.dit import DITVisitor
from mfcqi.smell_detection.detector_base import SmellDetector
from mfcqi.smell_detection.models import Smell, SmellCategory, SmellSeverity

LONG_METHOD_LINES = 45
LONG_PARAMETER_LIST = 5
GOD_CLASS_METHODS = 20
GOD_CLASS_FIELDS = 15
DEEP_INHERITANCE = 4
HIGH_COUPLING = 10

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


class ASTCodeSmellDetector(SmellDetector):
    """Detects production code smells using AST analysis."""

    def __init__(self) -> None:
        """Initialize detector."""
        self._coupling = CouplingBetweenObjects()

    @property
    def name(self) -> str:
        """Return detector name."""
        return "ast-code-smells"

    def detect(self, codebase: Path) -> list[Smell]:
        """Detect code smells in all analyzable Python files."""
        smells: list[Smell] = []
        for py_file in get_python_files(codebase):
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError):
                continue
            location = str(py_file.relative_to(codebase)) if codebase.is_dir() else py_file.name
            smells.extend(self._detect_in_tree(tree, location))
        return smells

    def _detect_in_tree(self, tree: ast.Module, file: str) -> list[Smell]:
        """Detect smells in one parsed file."""
        smells: list[Smell] = []
        inheritance = DITVisitor()
        inheritance.visit(tree)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                smells.extend(self._function_smells(node, file))
            elif isinstance(node, ast.ClassDef):
                depth = inheritance.calculate_dit_for_class(node.name)
                smells.extend(self._class_smells(node, tree, depth, file))
        return smells

    def _function_smells(self, node: FunctionNode, file: str) -> list[Smell]:
        """Detect Long Method and Long Parameter List."""
        smells = []
        lines = _body_lines(node)
        if lines >= LONG_METHOD_LINES:
            smells.append(
                self._smell(
                    "Long Method",
                    SmellCategory.IMPLEMENTATION,
                    SmellSeverity.MEDIUM,
                    f"{file}:{node.lineno}",
                    f"'{node.name}' has {lines} lines (threshold: {LONG_METHOD_LINES}).",
                )
            )
        parameters = _parameter_count(node)
        if parameters > LONG_PARAMETER_LIST:
            smells.append(
                self._smell(
                    "Long Parameter List",
                    SmellCategory.IMPLEMENTATION,
                    SmellSeverity.LOW,
                    f"{file}:{node.lineno}",
                    f"'{node.name}' takes {parameters} parameters "
                    f"(threshold: {LONG_PARAMETER_LIST}).",
                )
            )
        return smells

    def _class_smells(
        self, node: ast.ClassDef, tree: ast.Module, depth: int, file: str
    ) -> list[Smell]:
        """Detect God Class, Deep Inheritance, and High Coupling."""
        smells = []
        location = f"{file}:{node.lineno}"
        methods, fields = _method_count(node), _field_count(node)
        if methods > GOD_CLASS_METHODS or fields > GOD_CLASS_FIELDS:
            smells.append(
                self._smell(
                    "God Class",
                    SmellCategory.DESIGN,
                    SmellSeverity.HIGH,
                    location,
                    f"Class '{node.name}' has {methods} methods and {fields} fields.",
                )
            )
        if depth >= DEEP_INHERITANCE:
            smells.append(
                self._smell(
                    "Deep Inheritance",
                    SmellCategory.DESIGN,
                    SmellSeverity.MEDIUM,
                    location,
                    f"Class '{node.name}' has inheritance depth {depth} "
                    f"(threshold: {DEEP_INHERITANCE}).",
                )
            )
        coupling = len(self._coupling.coupled_names(node, tree))
        if coupling > HIGH_COUPLING:
            smells.append(
                self._smell(
                    "High Coupling",
                    SmellCategory.DESIGN,
                    SmellSeverity.MEDIUM,
                    location,
                    f"Class '{node.name}' references {coupling} project-level names "
                    f"(threshold: {HIGH_COUPLING}).",
                )
            )
        return smells

    def _smell(
        self,
        name: str,
        category: SmellCategory,
        severity: SmellSeverity,
        location: str,
        description: str,
    ) -> Smell:
        """Build a Smell whose ID is derived from its name."""
        return Smell(
            id=name.upper().replace(" ", "_"),
            name=name,
            category=category,
            severity=severity,
            location=location,
            tool=self.name,
            description=description,
        )


def _body_lines(node: FunctionNode) -> int:
    """Lines spanned by a function, not counting its docstring or decorators."""
    lines = (node.end_lineno or node.lineno) - node.lineno + 1
    if ast.get_docstring(node, clean=False) is not None:
        docstring = node.body[0]
        lines -= (docstring.end_lineno or docstring.lineno) - docstring.lineno + 1
    return lines


def _parameter_count(node: FunctionNode) -> int:
    """Number of declared parameters, excluding a leading self/cls."""
    args = node.args
    names = [arg.arg for arg in (*args.posonlyargs, *args.args)]
    if names and names[0] in {"self", "cls"}:
        names = names[1:]
    return len(names) + len(args.kwonlyargs) + bool(args.vararg) + bool(args.kwarg)


def _method_count(node: ast.ClassDef) -> int:
    """Number of methods, excluding the constructor."""
    return sum(
        isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name != "__init__"
        for item in node.body
    )


def _field_count(node: ast.ClassDef) -> int:
    """Number of distinct class-level and ``self.x`` fields; enum members are not fields."""
    if any(ast.unparse(base).endswith(("Enum", "Flag")) for base in node.bases):
        return 0
    fields: set[str] = set()
    for item in node.body:
        targets = item.targets if isinstance(item, ast.Assign) else []
        if isinstance(item, ast.AnnAssign):
            targets = [item.target]
        fields.update(target.id for target in targets if isinstance(target, ast.Name))
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fields.update(
                child.attr
                for child in ast.walk(item)
                if isinstance(child, ast.Attribute)
                and isinstance(child.ctx, ast.Store)
                and isinstance(child.value, ast.Name)
                and child.value.id == "self"
            )
    return len(fields)
