"""Tests for the standalone quality-gate command."""

from pathlib import Path

from click.testing import CliRunner

from mfcqi.cli.main import cli


def _project(tmp_path: Path, gates: str) -> Path:
    (tmp_path / "module.py").write_text('"""Doc."""\n\n\ndef f(x):\n    """Doc."""\n    return x\n')
    (tmp_path / ".mfcqi.yaml").write_text(gates)
    return tmp_path


def test_passing_gates_exit_zero(tmp_path: Path) -> None:
    gates = "quality_gates:\n  overall:\n    mfcqi_score: 0.5\n  metrics:\n    security: 0.8\n"
    result = CliRunner().invoke(cli, ["quality-gate", str(_project(tmp_path, gates))])
    assert result.exit_code == 0, result.output
    assert "PASS security" in result.output
    assert "ALL GATES PASS" in result.output


def test_failing_gate_exits_one(tmp_path: Path) -> None:
    gates = "quality_gates:\n  overall:\n    mfcqi_score: 1.1\n"
    result = CliRunner().invoke(cli, ["quality-gate", str(_project(tmp_path, gates))])
    assert result.exit_code == 1
    assert "1 gate(s) failed" in result.output


def test_explicit_config_and_invalid_config(tmp_path: Path) -> None:
    project = _project(tmp_path, "quality_gates:\n  overall:\n    mfcqi_score: 1.1\n")
    override = tmp_path / "other.yaml"
    override.write_text("quality_gates:\n  overall:\n    mfcqi_score: 0.1\n")
    args = ["quality-gate", str(project), "--config", str(override)]
    assert CliRunner().invoke(cli, args).exit_code == 0
    override.write_text("nothing: true\n")
    assert "quality_gates" in CliRunner().invoke(cli, args).output
