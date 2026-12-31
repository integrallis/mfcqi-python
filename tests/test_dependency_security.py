"""
Tests for Dependency Security metric using pip-audit.
"""

import tempfile
from pathlib import Path

import pytest

from mfcqi.core.metric import MetricUnavailableError


def test_metric_exists():
    """Test that DependencySecurityMetric class exists."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()
    assert metric is not None
    assert metric.get_name() == "Dependency Security"


def test_no_dependencies_perfect_score():
    """Test that codebase with no dependencies scores 1.0."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    with tempfile.TemporaryDirectory() as tmpdir:
        # Create Python file but no requirements
        test_file = Path(tmpdir) / "test.py"
        test_file.write_text("def foo(): pass")

        raw_score = metric.extract(Path(tmpdir))
        normalized = metric.normalize(raw_score)
        assert raw_score == 0.0
        assert normalized == 1.0


def test_no_vulnerabilities_perfect_score():
    """Test that up-to-date dependencies score 1.0."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    with tempfile.TemporaryDirectory() as tmpdir:
        # Create requirements with safe packages
        req_file = Path(tmpdir) / "requirements.txt"
        req_file.write_text(
            """
# These should have no known vulnerabilities
click>=8.1.0
rich>=13.0.0
"""
        )

        raw_score = metric.extract(Path(tmpdir))
        normalized = metric.normalize(raw_score)
        assert raw_score == 0.0
        assert normalized == 1.0


def test_vulnerabilities_reduce_score():
    """Test that vulnerabilities reduce the score."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    with tempfile.TemporaryDirectory() as tmpdir:
        # Create requirements with known vulnerable version
        req_file = Path(tmpdir) / "requirements.txt"
        req_file.write_text(
            """
# Old urllib3 with known CVE
urllib3==1.24.1
"""
        )

        raw_score = metric.extract(Path(tmpdir))
        normalized = metric.normalize(raw_score)

        # Should have detected vulnerabilities
        assert raw_score > 0.0
        # Score should be reduced
        assert normalized < 1.0


def test_critical_vulnerability_severe_penalty():
    """Test that critical vulnerabilities cause severe penalty."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    # Simulate 1 critical vulnerability (weight=10)
    raw_score = 10.0
    normalized = metric.normalize(raw_score)

    # Should drop score significantly
    assert normalized < 0.2  # Severe penalty for critical vuln


def test_multiple_vulnerabilities_weighted():
    """Test that multiple vulnerabilities are weighted correctly."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    # Test different weighted scores
    assert metric.normalize(0.0) == 1.0  # No vulns = perfect
    assert metric.normalize(5.0) < 0.5  # Moderate vulns
    assert metric.normalize(10.0) < 0.2  # High vulns
    assert metric.normalize(20.0) < 0.05  # Critical vulns


def test_scan_failures_are_recorded_separately():
    """Test dependency scanner failures are distinguishable from vulnerabilities."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()

    with tempfile.TemporaryDirectory() as tmpdir:
        setup_file = Path(tmpdir) / "setup.py"
        setup_file.write_text("from setuptools import setup\nsetup(name='example')\n")

        with pytest.raises(MetricUnavailableError, match="Unsupported dependency file format"):
            metric.extract(Path(tmpdir))

        assert metric.last_scan_errors[0]["file"] == str(setup_file)
        assert "Unsupported dependency file format" in metric.last_scan_errors[0]["error"]


def test_dependency_security_caches_scan_results(monkeypatch):
    """Test dependency scans are cached when dependency files do not change."""
    from mfcqi.analysis.tools.pip_audit_analyzer import PipAuditScanResult
    from mfcqi.metrics import dependency_security
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    class FakeAnalyzer:
        calls = 0

        def scan_dependency_file_with_status(self, _dep_file):
            FakeAnalyzer.calls += 1
            return PipAuditScanResult(vulnerabilities=[])

    monkeypatch.setattr(dependency_security, "PipAuditAnalyzer", FakeAnalyzer)

    metric = DependencySecurityMetric()

    with tempfile.TemporaryDirectory() as tmpdir:
        req_file = Path(tmpdir) / "requirements.txt"
        req_file.write_text("requests==2.31.0\n")

        assert metric.extract(Path(tmpdir)) == 0.0
        assert metric.extract(Path(tmpdir)) == 0.0
        assert FakeAnalyzer.calls == 1


def test_dependency_security_records_scan_timeout(monkeypatch):
    """Test dependency scans record timeout failures separately."""
    import time

    from mfcqi.analysis.tools.pip_audit_analyzer import PipAuditScanResult
    from mfcqi.metrics import dependency_security
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    class SlowAnalyzer:
        def scan_dependency_file_with_status(self, _dep_file):
            time.sleep(0.05)
            return PipAuditScanResult(vulnerabilities=[])

    monkeypatch.setattr(dependency_security, "PipAuditAnalyzer", SlowAnalyzer)

    metric = DependencySecurityMetric(scan_timeout=0.001)

    with tempfile.TemporaryDirectory() as tmpdir:
        req_file = Path(tmpdir) / "requirements.txt"
        req_file.write_text("requests==2.31.0\n")

        with pytest.raises(MetricUnavailableError, match="timed out"):
            metric.extract(Path(tmpdir))
        assert "timed out" in metric.last_scan_errors[0]["error"]


def test_metric_weight():
    """Test that weight is 0.75 based on research."""
    from mfcqi.metrics.dependency_security import DependencySecurityMetric

    metric = DependencySecurityMetric()
    assert metric.get_weight() == 0.75


class _ScriptedAnalyzer:
    """Returns one vulnerability for files named "bad", a failure for "down", otherwise clean."""

    def scan_dependency_file_with_status(self, dep_file):
        from mfcqi.analysis.tools.pip_audit_analyzer import PipAuditScanResult

        text = dep_file.read_text()
        if "down" in text:
            return PipAuditScanResult(vulnerabilities=[], success=False, error="service down")
        return PipAuditScanResult(vulnerabilities=[{"package": "bad"}] if "bad" in text else [])


@pytest.fixture
def scripted(monkeypatch):
    from mfcqi.metrics import dependency_security

    monkeypatch.setattr(dependency_security, "PipAuditAnalyzer", _ScriptedAnalyzer)
    return dependency_security.DependencySecurityMetric()


def test_known_vulnerabilities_count_even_if_another_scan_fails(scripted, tmp_path):
    """A partial scan that found something is still evidence, and the failure stays visible."""
    (tmp_path / "requirements.txt").write_text("bad")
    (tmp_path / "requirements-dev.txt").write_text("down")

    assert scripted.extract(tmp_path) == 2.0
    assert scripted.last_scan_errors[0]["error"] == "service down"


def test_failed_scan_is_retried_not_cached(scripted, tmp_path):
    """A service that recovers must be asked again."""
    requirements = tmp_path / "requirements.txt"
    requirements.write_text("down")
    for _ in range(2):
        with pytest.raises(MetricUnavailableError):
            scripted.extract(tmp_path)


def test_ignores_installed_packages_and_legacy_files_next_to_a_readable_one(scripted, tmp_path):
    """Neither a virtual environment nor a leftover setup.py makes the scan a failure."""
    (tmp_path / "requirements.txt").write_text("clean")
    (tmp_path / "setup.py").write_text("")
    package = tmp_path / ".venv" / "lib"
    package.mkdir(parents=True)
    (package / "requirements.txt").write_text("bad")

    assert scripted.extract(tmp_path) == 0.0
    assert scripted.last_scan_errors == []
