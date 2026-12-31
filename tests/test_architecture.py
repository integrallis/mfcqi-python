"""Tests for dependency cycles and propagation cost."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from mfcqi.architecture import DependencyGraph, GraphSummary, analyze_architecture
from mfcqi.cli.main import cli


def _graph(*edges: str) -> GraphSummary:
    graph = DependencyGraph()
    for edge in edges:
        graph.add_dependency(edge[0], edge[1])
    return graph.summarize()


def _write(root: Path, files: dict[str, str]) -> Path:
    for name, code in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code)
    return root


def _modules(root: Path) -> GraphSummary:
    report = analyze_architecture(root)
    assert report is not None
    return report.modules


def test_chain_has_no_cycle() -> None:
    summary = _graph("ab", "bc")
    assert summary.cycles == []
    # a reaches 3 nodes, b 2, c 1.
    assert summary.propagation_cost == pytest.approx(6 / 9)


def test_separate_and_nested_cycles_are_grouped() -> None:
    summary = _graph("ab", "bc", "ca", "bd", "db", "ce", "ef", "fe", "gg")
    assert summary.cycles == [["a", "b", "c", "d"], ["e", "f"]]
    assert summary.dependencies == 8
    assert summary.propagation_cost == pytest.approx((4 * 6 + 2 * 2 + 1) / 49)


def test_long_chain_does_not_overflow() -> None:
    graph = DependencyGraph()
    for i in range(5000):
        graph.add_dependency(str(i), str(i + 1))
    assert graph.summarize().cycles == []


def test_single_node_has_no_propagation() -> None:
    assert DependencyGraph(["a"]).summarize() == GraphSummary(1, 0, [], 0.0)


@pytest.mark.parametrize("layout", ["", "src/"])
@pytest.mark.parametrize(
    "statement",
    [
        "from pkg.sub.b import thing",
        "import pkg.sub.b",
        "from pkg.sub import b",
        "from .sub import b",
        "from .sub.b import thing",
        "def f():\n    from pkg.sub import b",
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from pkg.sub import b",
    ],
)
def test_import_forms_resolve(tmp_path: Path, layout: str, statement: str) -> None:
    files = {"__init__.py": "", "a.py": statement, "sub/__init__.py": "", "sub/b.py": ""}
    _write(tmp_path / layout / "pkg", files)
    _write(tmp_path / layout / "pkg", {"sub/b.py": "from .. import a"})
    summary = _modules(tmp_path)
    assert summary.cycles == [["pkg.a", "pkg.sub.b"]]
    assert summary.count == 2


def test_package_directory_can_be_analyzed_directly(tmp_path: Path) -> None:
    _write(tmp_path / "pkg", {"__init__.py": "", "a.py": "import pkg.b", "b.py": "import pkg.a"})
    assert _modules(tmp_path / "pkg").cycles == [["pkg.a", "pkg.b"]]


def test_reexporting_package_is_a_module(tmp_path: Path) -> None:
    files = {"__init__.py": "from pkg.a import x", "a.py": "from pkg import y\nx = 1"}
    _write(tmp_path / "pkg", files)
    assert _modules(tmp_path).cycles == [["pkg", "pkg.a"]]


def test_external_and_standard_library_imports_are_ignored(tmp_path: Path) -> None:
    files = {"a.py": "import json, requests", "tools/json.py": "", "tools/requests.py": ""}
    assert _modules(_write(tmp_path, files)).dependencies == 0


def test_ambiguous_name_resolves_to_closest_file(tmp_path: Path) -> None:
    files = {
        f"{d}/{n}.py": c for d in "xy" for n, c in {"main": "import helper", "helper": ""}.items()
    }
    summary = _modules(_write(tmp_path, files))
    assert (summary.count, summary.dependencies) == (4, 2)


def test_unparseable_and_empty_codebases(tmp_path: Path) -> None:
    assert analyze_architecture(tmp_path) is None
    _write(tmp_path, {"bad.py": "def broken(:"})
    assert _modules(tmp_path).count == 1
    assert analyze_architecture(tmp_path / "bad.py") is None


def test_package_cycle_without_module_cycle(tmp_path: Path) -> None:
    files = {"p/a.py": "import q.b", "p/c.py": "", "q/b.py": "import p.c"}
    report = analyze_architecture(_write(tmp_path, files))
    assert report is not None
    assert report.modules.cycles == []
    assert report.packages.cycles == [["p", "q"]]


def test_cli_reports_architecture_without_scoring_it() -> None:
    fixture = str(Path(__file__).parent / "fixtures" / "parity" / "cyclic")
    runner = CliRunner()
    data = json.loads(runner.invoke(cli, ["analyze", fixture, "--format", "json"]).output)
    assert data["architecture"]["packages"]["cycles"] == [["shop.billing", "shop.orders"]]
    assert "architecture" not in data["metrics"]
    text = runner.invoke(cli, ["analyze", fixture]).output
    assert "Modules: 3, dependency cycles: 1, propagation cost: 78%" in text
