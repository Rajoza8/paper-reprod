"""Report generator — compares reproduction results against paper claims."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from paper_reprod.core.config import MetricExpectation, ReproductionConfig
from paper_reprod.core.pipeline import PipelineResult

logger = logging.getLogger(__name__)


@dataclass
class MetricComparison:
    """Comparison of a single metric against the paper's claim."""

    name: str
    expected: float
    actual: float | None
    tolerance: float
    within_tolerance: bool
    delta: float | None = None
    delta_pct: float | None = None


@dataclass
class ReproductionReport:
    """Full report of a reproduction attempt."""

    paper_title: str
    paper_authors: list[str]
    success: bool
    metric_comparisons: list[MetricComparison] = field(default_factory=list)
    steps_summary: list[dict[str, Any]] = field(default_factory=list)
    total_duration_seconds: float = 0.0
    notes: list[str] = field(default_factory=list)


def compare_metrics(
    expected: list[MetricExpectation],
    actual: dict[str, float],
) -> list[MetricComparison]:
    """Compare actual metrics against expected values from the paper."""
    comparisons = []
    for exp in expected:
        actual_val = actual.get(exp.name)
        if actual_val is None:
            comparisons.append(
                MetricComparison(
                    name=exp.name,
                    expected=exp.expected,
                    actual=None,
                    tolerance=exp.tolerance,
                    within_tolerance=False,
                )
            )
            continue

        delta = actual_val - exp.expected
        delta_pct = abs(delta) / abs(exp.expected) if exp.expected != 0 else float("inf")
        within = delta_pct <= exp.tolerance

        comparisons.append(
            MetricComparison(
                name=exp.name,
                expected=exp.expected,
                actual=actual_val,
                tolerance=exp.tolerance,
                within_tolerance=within,
                delta=delta,
                delta_pct=delta_pct,
            )
        )

    return comparisons


def generate_report(
    config: ReproductionConfig,
    pipeline_result: PipelineResult,
) -> ReproductionReport:
    """Generate a reproduction report from config and pipeline results."""
    comparisons = compare_metrics(
        config.expected_metrics, pipeline_result.final_metrics
    )

    steps_summary = [
        {
            "name": s.name,
            "status": s.status,
            "duration": f"{s.duration_seconds:.1f}s",
            "metrics": s.metrics,
            "error": s.error,
        }
        for s in pipeline_result.step_results
    ]

    all_within = all(c.within_tolerance for c in comparisons)
    success = pipeline_result.success and all_within

    notes = []
    if not pipeline_result.success:
        notes.append("Pipeline did not complete successfully.")
    for c in comparisons:
        if not c.within_tolerance:
            if c.actual is None:
                notes.append(f"Metric '{c.name}' was not produced.")
            else:
                notes.append(
                    f"Metric '{c.name}': expected {c.expected}, got {c.actual} "
                    f"(delta {c.delta_pct:.1%}, tolerance {c.tolerance:.1%})."
                )

    return ReproductionReport(
        paper_title=config.paper.title,
        paper_authors=config.paper.authors,
        success=success,
        metric_comparisons=comparisons,
        steps_summary=steps_summary,
        total_duration_seconds=pipeline_result.total_duration_seconds,
        notes=notes,
    )


def render_markdown(report: ReproductionReport) -> str:
    """Render a reproduction report as Markdown."""
    lines = []
    lines.append(f"# Reproduction Report: {report.paper_title}")
    lines.append("")
    if report.paper_authors:
        lines.append(f"**Authors:** {', '.join(report.paper_authors)}")
        lines.append("")

    status = "PASS" if report.success else "FAIL"
    lines.append(f"**Overall Status:** {status}")
    lines.append(f"**Total Duration:** {report.total_duration_seconds:.1f}s")
    lines.append("")

    # Metrics table
    if report.metric_comparisons:
        lines.append("## Metrics Comparison")
        lines.append("")
        lines.append("| Metric | Expected | Actual | Delta (%) | Status |")
        lines.append("|--------|----------|--------|-----------|--------|")
        for c in report.metric_comparisons:
            actual_str = f"{c.actual:.4f}" if c.actual is not None else "N/A"
            delta_str = f"{c.delta_pct:.1%}" if c.delta_pct is not None else "N/A"
            status_str = "PASS" if c.within_tolerance else "FAIL"
            lines.append(
                f"| {c.name} | {c.expected:.4f} | {actual_str} | {delta_str} | {status_str} |"
            )
        lines.append("")

    # Steps summary
    if report.steps_summary:
        lines.append("## Pipeline Steps")
        lines.append("")
        for s in report.steps_summary:
            icon = {"success": "[OK]", "failed": "[FAIL]", "skipped": "[SKIP]"}.get(
                s["status"], "[?]"
            )
            lines.append(f"- {icon} **{s['name']}** ({s['duration']})")
            if s.get("error"):
                lines.append(f"  - Error: {s['error'][:200]}")
        lines.append("")

    # Notes
    if report.notes:
        lines.append("## Notes")
        lines.append("")
        for note in report.notes:
            lines.append(f"- {note}")
        lines.append("")

    return "\n".join(lines)


def save_report(
    report: ReproductionReport,
    output_dir: str | Path,
    formats: list[str] | None = None,
) -> list[Path]:
    """Save the report in one or more formats."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    formats = formats or ["markdown", "json"]
    paths = []

    if "markdown" in formats:
        md_path = output_dir / "report.md"
        md_path.write_text(render_markdown(report))
        logger.info("Markdown report saved to %s", md_path)
        paths.append(md_path)

    if "json" in formats:
        json_path = output_dir / "report.json"
        data = {
            "paper_title": report.paper_title,
            "paper_authors": report.paper_authors,
            "success": report.success,
            "total_duration_seconds": report.total_duration_seconds,
            "metric_comparisons": [
                {
                    "name": c.name,
                    "expected": c.expected,
                    "actual": c.actual,
                    "tolerance": c.tolerance,
                    "within_tolerance": c.within_tolerance,
                    "delta": c.delta,
                    "delta_pct": c.delta_pct,
                }
                for c in report.metric_comparisons
            ],
            "steps_summary": report.steps_summary,
            "notes": report.notes,
        }
        with open(json_path, "w") as f:
            json.dump(data, f, indent=2)
        logger.info("JSON report saved to %s", json_path)
        paths.append(json_path)

    return paths
