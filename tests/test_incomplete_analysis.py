"""An analysis that missed something must say so and must not score it as good."""

import json

import pytest
from click.testing import CliRunner

from mfcqi.calculator import MFCQICalculator
from mfcqi.cli.main import cli
from mfcqi.cli.utils.output import incomplete_lines
from mfcqi.core.metric import MetricUnavailableError
from mfcqi.core.source_coverage import measure_source_coverage
from mfcqi.metrics.dependency_security import DependencySecurityMetric

GOOD = '"""Module."""\n\n\ndef add(a, b):\n    """Add."""\n    return a + b\n'


@pytest.fixture
def offline(monkeypatch):
    """Make every dependency scan fail."""

    def fail(self, codebase):
        raise MetricUnavailableError("service unreachable")

    monkeypatch.setattr(DependencySecurityMetric, "extract", fail)


@pytest.fixture
def partial(tmp_path):
    """A project where one of two files does not parse."""
    (tmp_path / "good.py").write_text(GOOD)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "bad.py").write_text("x = 1\ndef broken(:\n")
    return tmp_path


def _run(*args):
    return CliRunner().invoke(cli, [str(arg) for arg in args])


def test_coverage_lists_file_line_and_reason(partial):
    coverage = measure_source_coverage(partial)

    assert (coverage.discovered, coverage.parsed, coverage.complete) == (2, 1, False)
    failure = coverage.failures[0]
    assert failure.file.replace("\\", "/") == "pkg/bad.py"
    assert failure.line == 2
    assert failure.reason


def test_unreadable_file_is_a_failure_not_a_crash(tmp_path):
    (tmp_path / "latin.py").write_bytes(b"x = '\xff'\n")

    assert measure_source_coverage(tmp_path).failures[0].line is None


def test_nothing_parsed_scores_zero(tmp_path):
    (tmp_path / "bad.py").write_text("def broken(:\n")
    calculator = MFCQICalculator()

    assert calculator.calculate(tmp_path) == 0.0
    assert calculator.get_detailed_metrics(tmp_path)["mfcqi_score"] == 0.0


def test_unavailable_metric_is_left_out_of_the_score(offline, tmp_path):
    (tmp_path / "good.py").write_text(GOOD)
    calculator = MFCQICalculator()
    scores = calculator.get_detailed_metrics(tmp_path)

    status = calculator.last_metric_statuses["dependency_security"]
    assert status == {"status": "unavailable", "error": "service unreachable"}
    assert "dependency_security" not in scores
    without = MFCQICalculator()
    del without.metrics["dependency_security"]
    assert scores["mfcqi_score"] == pytest.approx(without.calculate(tmp_path))
    assert calculator.calculate(tmp_path) == pytest.approx(scores["mfcqi_score"])


@pytest.mark.parametrize("output_format", ["terminal", "markdown", "html"])
def test_reports_say_what_is_missing(offline, partial, output_format):
    output = _run("analyze", partial, "--skip-llm", "--format", output_format).output

    assert "Incomplete: 1 of 2 files" in output
    assert "bad.py:2" in output
    assert "Dependency Security was not measured" in " ".join(output.replace("│", " ").split())


def test_complete_analysis_has_no_warning(tmp_path):
    (tmp_path / "good.py").write_text(GOOD)

    assert "Incomplete" not in _run("analyze", tmp_path, "--skip-llm").output


def test_json_and_sarif_expose_missing_parts(offline, partial):
    report = json.loads(_run("analyze", partial, "--skip-llm", "--format", "json").output)
    assert report["source_files"]["parsed"] == 1
    assert report["source_files"]["failed"][0]["line"] == 2
    assert report["metric_statuses"]["dependency_security"]["status"] == "unavailable"

    sarif = json.loads(_run("analyze", partial, "--skip-llm", "--format", "sarif").output)
    notes = sarif["runs"][0]["invocations"][0]["toolExecutionNotifications"]
    location = notes[0]["locations"][0]["physicalLocation"]
    assert location["artifactLocation"]["uri"] == "pkg/bad.py"
    assert location["region"]["startLine"] == 2
    assert "not measured" in notes[1]["message"]["text"]


def test_multiple_paths_add_up_their_coverage(partial, tmp_path_factory):
    other = tmp_path_factory.mktemp("other")
    (other / "good.py").write_text(GOOD)
    report = json.loads(_run("analyze", partial, other, "--skip-llm", "--format", "json").output)

    assert report["source_files"]["discovered"] == 3
    assert report["source_files"]["parsed"] == 2


@pytest.mark.parametrize("section", ["metrics", "overall"])
def test_gate_on_an_unmeasured_metric_fails(offline, tmp_path, section):
    (tmp_path / "good.py").write_text(GOOD)
    gates = tmp_path / ".mfcqi.yaml"
    gates.write_text(f"quality_gates:\n  {section}:\n    dependency_security: 0.1\n")

    gate = _run("quality-gate", tmp_path)
    assert gate.exit_code == 1
    assert _run("analyze", tmp_path, "--skip-llm", "--quality-gate").exit_code == 1
    if section == "metrics":
        assert "FAIL dependency_security: not measured" in gate.output

    gates.write_text("quality_gates:\n  metrics:\n    documentation_coverage: 0.1\n")
    assert _run("quality-gate", tmp_path).exit_code == 0


def test_badge_warns_without_touching_the_badge(offline, partial):
    result = _run("badge", partial, "--format", "json")
    assert json.loads(result.stdout)["label"] == "MFCQI"
    assert "Incomplete: 1 of 2 files" in result.stderr
    assert "Dependency Security was not measured" in result.stderr


def test_partly_failed_scan_is_reported():
    result = {"metric_statuses": {"dependency_security": {"status": "ok", "warnings": ["a: down"]}}}
    assert incomplete_lines(result) == ["Incomplete: Dependency Security: a: down"]
