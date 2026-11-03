"""Small explicit metric functions; labels are independent of predictions."""

from __future__ import annotations

from collections.abc import Iterable
from math import isfinite
from statistics import median
from typing import Any


def binary_metrics(expected: Iterable[bool], predicted: Iterable[bool]) -> dict[str, Any]:
    truth = list(expected)
    output = list(predicted)
    if len(truth) != len(output):
        raise ValueError("Expected and predicted labels must have equal lengths")
    if any(type(value) is not bool for value in [*truth, *output]):
        raise ValueError("Binary metrics require explicit bool labels; null/strings are not negatives")
    tp = sum(actual and guess for actual, guess in zip(truth, output, strict=True))
    fp = sum(not actual and guess for actual, guess in zip(truth, output, strict=True))
    fn = sum(actual and not guess for actual, guess in zip(truth, output, strict=True))
    tn = sum(not actual and not guess for actual, guess in zip(truth, output, strict=True))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "sample_count": len(truth),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def set_metrics(expected: set[str], predicted: set[str]) -> dict[str, Any]:
    universe = sorted(expected | predicted)
    return binary_metrics(
        [item in expected for item in universe], [item in predicted for item in universe]
    )


def summary_seconds(values: list[float]) -> dict[str, float | int | None]:
    if any(not isfinite(value) or value < 0 for value in values):
        raise ValueError("Latencies must be finite nonnegative seconds")
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "mean": sum(ordered) / len(ordered) if ordered else None,
        "p50": median(ordered) if ordered else None,
        "max": ordered[-1] if ordered else None,
    }
