"""Builds module and package dependency graphs from import statements.

The results are informational: they are reported next to the MFCQI score but are not
part of it, because thresholds have not been calibrated against reference projects.
"""

import ast
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mfcqi.architecture.graph import DependencyGraph, GraphSummary
from mfcqi.core.file_utils import get_python_files


@dataclass(frozen=True)
class ArchitectureReport:
    """Dependency structure of a codebase at module and package level."""

    modules: GraphSummary
    packages: GraphSummary

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable form."""
        return {"modules": self.modules.to_dict(), "packages": self.packages.to_dict()}


def analyze_architecture(*codebases: Path) -> ArchitectureReport | None:
    """Measure dependencies between the modules found under the given directories.

    Every import counts, including those inside functions and ``TYPE_CHECKING`` blocks:
    they avoid import-time errors but the modules still depend on each other.

    Args:
        codebases: Directories to analyze together as one system.

    Returns:
        The report, or None if no directory contains Python modules.
    """
    project = _Project([path.resolve() for path in codebases if path.is_dir()])
    if not project.names:
        return None

    # Bare package markers hold no code; one only appears if something imports from it.
    files = [file for file in project.names if not _is_package_marker(file)]
    modules = DependencyGraph(project.names[file] for file in files)
    packages = DependencyGraph(project.package_of(file) for file in files)
    for file in files:
        for target in project.dependencies(file):
            modules.add_dependency(project.names[file], project.names[target])
            packages.add_dependency(project.package_of(file), project.package_of(target))
    return ArchitectureReport(modules.summarize(), packages.summarize())


class _Project:
    """Resolves import statements to files inside the analyzed directories."""

    def __init__(self, roots: list[Path]) -> None:
        self._roots = roots
        files = sorted({file for root in roots for file in get_python_files(root)})
        self._package_dirs = {file.parent for file in files if file.name == "__init__.py"}
        self._files = set(files)
        self._by_name: dict[str, list[Path]] = defaultdict(list)
        for file in files:
            for name in self._importable_names(file):
                self._by_name[name].append(file)
        self.names = self._display_names(files)

    def package_of(self, file: Path) -> str:
        """Name of the package containing a module; a package belongs to itself."""
        name = self.names[file]
        if file.name == "__init__.py":
            return name
        return name.rpartition(".")[0] or "(top level)"

    def dependencies(self, file: Path) -> set[Path]:
        """Files imported by a module."""
        try:
            tree = ast.parse(file.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            return set()
        found: set[Path] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [self._find(alias.name, file) for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                targets = [self._from_target(node, alias.name, file) for alias in node.names]
            else:
                continue
            found.update(target for target in targets if target is not None)
        found.discard(file)
        return found

    def _from_target(self, node: ast.ImportFrom, name: str, importer: Path) -> Path | None:
        """Resolve ``from X import name`` to the submodule ``X.name``, else to ``X``."""
        if node.level:
            base = importer.parent
            for _ in range(node.level - 1):
                base = base.parent
            base = base.joinpath(*(node.module or "").split(".")) if node.module else base
            return self._file_at(base / name) or self._file_at(base)
        module = node.module or ""
        return self._find(f"{module}.{name}", importer) or self._find(module, importer)

    def _file_at(self, path: Path) -> Path | None:
        """The module file for an extensionless path, if it was analyzed."""
        for candidate in (path / "__init__.py", path.with_name(path.name + ".py")):
            if candidate in self._files:
                return candidate
        return None

    def _find(self, name: str, importer: Path) -> Path | None:
        """Resolve an absolute module name; the closest file wins when ambiguous."""
        if name.partition(".")[0] in sys.stdlib_module_names:
            return None
        candidates = [
            file
            for file in self._by_name.get(name, ())
            # A bare top-level name is only importable from its own directory or a source root.
            if "." in name or self._is_top_level(file) or self._home(file) == importer.parent
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda file: len(os.path.commonpath([file, importer])))

    @staticmethod
    def _home(file: Path) -> Path:
        """Directory that must be on ``sys.path`` for the file's last name to be importable."""
        return file.parent.parent if file.name == "__init__.py" else file.parent

    def _is_top_level(self, file: Path) -> bool:
        """Whether the file sits directly in a source root or is itself a top-level package."""
        home = self._home(file)
        if file.name == "__init__.py":
            return home not in self._package_dirs
        return any(home in (root, root / "src", root / "lib") for root in self._roots)

    def _importable_names(self, file: Path) -> set[str]:
        """Dotted names by which other modules could import the file."""
        names = {self._import_name(file)}
        if file.parent not in self._package_dirs:
            names.add(file.stem)  # Scripts can import their neighbours by bare name.
        for root in self._roots:
            for source_root in (root, root / "src", root / "lib"):
                if file.is_relative_to(source_root):
                    names.add(_dotted(file, source_root))
        names.discard("")
        return names

    def _import_name(self, file: Path) -> str:
        """The dotted name other modules would normally use to import the file."""
        root = max(
            (root for root in self._roots if file.is_relative_to(root)),
            key=lambda root: len(root.parts),
        )
        if not (root / "__init__.py").exists() and not (file.parent / "__init__.py").exists():
            # Not in a regular package: a script or a namespace package below a source root.
            for source_root in (root / "src", root / "lib", root):
                if file.is_relative_to(source_root):
                    return _dotted(file, source_root)
        # Walk up to the outermost regular package, which may enclose the analyzed root.
        top = root if (root / "__init__.py").exists() else file.parent
        while (top / "__init__.py").exists() and top != top.parent:
            top = top.parent
        return _dotted(file, top)

    def _display_names(self, files: list[Path]) -> dict[Path, str]:
        """Import name where unique, otherwise the path below the analyzed directory."""
        names = {file: self._import_name(file) for file in files}
        users: dict[str, int] = defaultdict(int)
        for name in names.values():
            users[name] += 1
        base = Path(os.path.commonpath(self._roots)) if self._roots else Path()
        return {
            file: name if name and users[name] == 1 else _dotted(file, base) or base.name
            for file, name in names.items()
        }


def _is_package_marker(file: Path) -> bool:
    """Whether a file is an ``__init__.py`` with nothing but comments or a docstring."""
    if file.name != "__init__.py":
        return False
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return False
    return all(isinstance(node, ast.Expr) for node in tree.body)


def _dotted(file: Path, root: Path) -> str:
    """Convert a file path below root to a dotted module name."""
    relative = file.relative_to(root)
    parts = relative.parent.parts if file.name == "__init__.py" else relative.with_suffix("").parts
    return ".".join(parts)
