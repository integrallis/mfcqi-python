"""How much of a codebase could be parsed, so a partial analysis is never mistaken for a full one."""

import ast
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mfcqi.core.file_utils import get_python_files


@dataclass(frozen=True)
class ParseFailure:
    """A source file that could not be parsed, and so is missing from the score."""

    file: str
    line: int | None
    reason: str


@dataclass(frozen=True)
class SourceCoverage:
    """Counts of discovered and parsed source files, with the failures."""

    discovered: int = 0
    failures: tuple[ParseFailure, ...] = field(default_factory=tuple)

    @property
    def parsed(self) -> int:
        """Number of files that contribute to the score."""
        return self.discovered - len(self.failures)

    @property
    def complete(self) -> bool:
        """Whether every discovered file was parsed."""
        return not self.failures

    def merge(self, other: "SourceCoverage") -> "SourceCoverage":
        """Combine the coverage of two separately analyzed paths."""
        return SourceCoverage(self.discovered + other.discovered, self.failures + other.failures)

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON form, shared with the Java edition."""
        return {
            "discovered": self.discovered,
            "parsed": self.parsed,
            "failed": [
                {"file": failure.file, "line": failure.line, "reason": failure.reason}
                for failure in self.failures
            ],
        }


def measure_source_coverage(codebase: Path) -> SourceCoverage:
    """Parse every Python file the metrics analyze and record the ones that fail."""
    files = get_python_files(codebase)
    failures = []
    for file in files:
        name = str(file.relative_to(codebase)) if file != codebase else file.name
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                ast.parse(file.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            failures.append(ParseFailure(name, exc.lineno, exc.msg))
        except (OSError, ValueError, RecursionError) as exc:
            failures.append(ParseFailure(name, None, str(exc) or type(exc).__name__))
    return SourceCoverage(len(files), tuple(failures))
