"""Tests for the built-in production code smell detector."""

from pathlib import Path

from mfcqi.calculator import MFCQICalculator
from mfcqi.smell_detection.ast_code_smells import ASTCodeSmellDetector


def _ids(tmp_path: Path, code: str) -> list[str]:
    (tmp_path / "module.py").write_text(code)
    return sorted(smell.id for smell in ASTCodeSmellDetector().detect(tmp_path))


def test_clean_code_has_no_smells(tmp_path: Path) -> None:
    assert _ids(tmp_path, "class A:\n    def run(self, x):\n        return x\n") == []


def test_long_method_excludes_docstring(tmp_path: Path) -> None:
    body = "".join(f"    x{i} = {i}\n" for i in range(43))
    docstring = '    """Doc.\n' + "    more\n" * 20 + '    """\n'
    assert _ids(tmp_path, "def f():\n" + docstring + body) == []
    assert _ids(tmp_path, "async def f():\n" + body + "    y = 1\n") == ["LONG_METHOD"]


def test_long_parameter_list_excludes_self(tmp_path: Path) -> None:
    code = "class A:\n    def f(self, a, b, c, d, {}):\n        pass\n"
    assert _ids(tmp_path, code.format("e")) == []
    assert _ids(tmp_path, code.format("*, e, f")) == ["LONG_PARAMETER_LIST"]


def test_god_class_by_methods_or_fields(tmp_path: Path) -> None:
    methods = "".join(f"    def m{i}(self):\n        pass\n" for i in range(21))
    fields = "".join(f"        self.f{i} = 0\n" for i in range(16))
    assert _ids(tmp_path, "class A:\n" + methods) == ["GOD_CLASS"]
    assert _ids(tmp_path, "class A:\n    def __init__(self):\n" + fields) == ["GOD_CLASS"]


def test_large_enum_is_not_a_god_class(tmp_path: Path) -> None:
    members = "".join(f"    M{i} = {i}\n" for i in range(30))
    assert _ids(tmp_path, "import enum\nclass Color(enum.Enum):\n" + members) == []


def test_deep_inheritance(tmp_path: Path) -> None:
    code = "class C0: pass\n" + "".join(f"class C{i}(C{i - 1}): pass\n" for i in range(1, 5))
    assert _ids(tmp_path, code) == ["DEEP_INHERITANCE"]


def test_high_coupling_ignores_standard_library(tmp_path: Path) -> None:
    calls = "".join(f"        {{}}{i}()\n" for i in range(11))
    code = "class A:\n    def f(self):\n" + calls.format(*["Dep"] * 11)
    assert _ids(tmp_path, code) == ["HIGH_COUPLING"]
    stdlib = "from json import " + ", ".join(f"loads as Dep{i}" for i in range(11)) + "\n"
    assert _ids(tmp_path, stdlib + code) == []


def test_unparseable_file_is_skipped(tmp_path: Path) -> None:
    assert _ids(tmp_path, "def broken(:\n") == []


def test_default_calculator_reports_production_smells(tmp_path: Path) -> None:
    methods = "".join(f"    def m{i}(self):\n        pass\n" for i in range(21))
    (tmp_path / "module.py").write_text("class A:\n" + methods)
    assert MFCQICalculator().get_detailed_metrics(tmp_path)["code_smell_density"] < 1.0
