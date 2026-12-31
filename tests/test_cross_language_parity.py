"""Pins Python scores for programs that also exist, translated to Java, in the Java edition.

``expected.json`` and ``architecture.json`` in ``fixtures/parity`` are generated from this
edition and copied verbatim to
``mfcqi-engine/src/test/resources/parity`` in mfcqi-java, whose ``CrossLanguageParityTest``
scores the Java translations against it. If a deliberate scoring change breaks this test,
regenerate with ``python tests/test_cross_language_parity.py`` and update the copies.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from mfcqi.architecture import analyze_architecture
from mfcqi.calculator import MFCQICalculator

PARITY = Path(__file__).parent / "fixtures" / "parity"
EXPECTED_FILE = PARITY / "expected.json"
ARCHITECTURE_FILE = PARITY / "architecture.json"
CASES = sorted(path.name for path in PARITY.iterdir() if path.is_dir())


def _scores(case: str) -> dict[str, float]:
    scores = MFCQICalculator().get_detailed_metrics(PARITY / case)
    return {name: round(score, 4) for name, score in scores.items()}


@pytest.mark.parametrize("case", CASES)
def test_scores_match_golden_values(case: str) -> None:
    expected = json.loads(EXPECTED_FILE.read_text())
    assert _scores(case) == pytest.approx(expected[case], abs=0.001)


def _architecture() -> dict[str, Any]:
    report = analyze_architecture(PARITY / "cyclic")
    assert report is not None
    return report.to_dict()


def test_architecture_matches_golden_values() -> None:
    assert _architecture() == json.loads(ARCHITECTURE_FILE.read_text())


if __name__ == "__main__":
    EXPECTED_FILE.write_text(json.dumps({case: _scores(case) for case in CASES}, indent=2) + "\n")
    ARCHITECTURE_FILE.write_text(json.dumps(_architecture(), indent=2) + "\n")
