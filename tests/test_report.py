"""Tests for the reporting module."""

from paper_reprod.core.config import MetricExpectation
from paper_reprod.reporting.report import compare_metrics


def test_compare_metrics_within_tolerance():
    expected = [
        MetricExpectation(name="accuracy", expected=0.95, tolerance=0.05),
    ]
    actual = {"accuracy": 0.94}
    comparisons = compare_metrics(expected, actual)
    assert len(comparisons) == 1
    assert comparisons[0].within_tolerance is True


def test_compare_metrics_outside_tolerance():
    expected = [
        MetricExpectation(name="accuracy", expected=0.95, tolerance=0.01),
    ]
    actual = {"accuracy": 0.80}
    comparisons = compare_metrics(expected, actual)
    assert len(comparisons) == 1
    assert comparisons[0].within_tolerance is False


def test_compare_metrics_missing():
    expected = [
        MetricExpectation(name="accuracy", expected=0.95, tolerance=0.05),
    ]
    actual = {}
    comparisons = compare_metrics(expected, actual)
    assert comparisons[0].actual is None
    assert comparisons[0].within_tolerance is False
