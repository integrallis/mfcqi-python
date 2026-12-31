"""
Quality-gate command implementation.
"""

from pathlib import Path

import click

from mfcqi.calculator import MFCQICalculator
from mfcqi.cli.utils.output import incomplete_lines
from mfcqi.quality_gates import (
    QualityGateConfig,
    QualityGateEvaluator,
    find_quality_gate_config,
)


@click.command("quality-gate")
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to a quality-gate config (.yaml). Defaults to .mfcqi.yaml lookup.",
)
@click.pass_context
def quality_gate(ctx: click.Context, path: Path, config_path: Path | None) -> None:
    """Evaluate the codebase against quality-gate thresholds."""
    config_path = config_path or find_quality_gate_config(path if path.is_dir() else path.parent)
    try:
        config = (
            QualityGateConfig.from_file(config_path)
            if config_path
            else QualityGateConfig.from_defaults()
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    calculator = MFCQICalculator()
    scores = calculator.get_detailed_metrics(path)
    overall = scores.pop("mfcqi_score", 0.0)
    result = QualityGateEvaluator(config).evaluate(
        {
            "mfcqi_score": overall,
            "metric_scores": scores,
            "metric_statuses": calculator.last_metric_statuses,
        }
    )

    click.echo(f"MFCQI score: {overall:.3f}")
    for line in incomplete_lines(
        {
            "metric_statuses": calculator.last_metric_statuses,
            "source_files": calculator.last_source_coverage.to_dict(),
        }
    ):
        click.echo(line)
    click.echo(f"Overall gate: {'PASS' if result.overall_result else 'FAIL'}")
    for gate in result.metric_results:
        verdict = "PASS" if gate["passed"] else "FAIL"
        actual = "not measured" if gate["actual"] is None else f"{gate['actual']:.3f}"
        click.echo(f"  {verdict} {gate['metric']}: {actual} (threshold {gate['threshold']:.3f})")
    click.echo(
        "Result: "
        + ("ALL GATES PASS" if result.passed else f"{result.failed_count} gate(s) failed")
    )
    if not result.passed:
        ctx.exit(1)
