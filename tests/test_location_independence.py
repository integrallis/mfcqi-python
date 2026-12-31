"""Scores must not depend on where a project is checked out."""

import shutil
from pathlib import Path

import pytest

from mfcqi.calculator import MFCQICalculator

INSECURE = Path(__file__).parent / "fixtures" / "parity" / "insecure"
NESTED = Path(__file__).parent / "fixtures" / "parity" / "nested"


@pytest.mark.parametrize("parent", ["build", ".work", "testing", "tests", "latest"])
@pytest.mark.parametrize("source", [INSECURE, NESTED], ids=["insecure", "nested"])
def test_parent_directory_name_does_not_change_scores(
    tmp_path: Path, parent: str, source: Path
) -> None:
    project = tmp_path / parent / "project"
    shutil.copytree(source, project)
    assert MFCQICalculator().get_detailed_metrics(project) == pytest.approx(
        MFCQICalculator().get_detailed_metrics(source)
    )


def test_secrets_are_found_when_checkout_path_looks_like_a_test(tmp_path: Path) -> None:
    from mfcqi.metrics.secrets_exposure import SecretsExposureMetric

    project = tmp_path / "test_checkout"
    project.mkdir()
    marker = "-----BEGIN RSA " + "PRIVATE KEY-----"
    (project / "settings.py").write_text(f'KEY = """{marker}"""\n')
    assert SecretsExposureMetric().extract(project) == 1.0
    (project / "settings.py").rename(project / "test_settings.py")
    assert SecretsExposureMetric().extract(project) == 0.0
