import pytest

from evaluation.metrics import binary_metrics, set_metrics, summary_seconds


def test_metrics_count_errors_and_do_not_inflate_zero_denominators():
    result = binary_metrics([True, True, False, False], [True, False, True, False])
    assert result["true_positives"] == result["false_positives"] == result["false_negatives"] == 1
    assert result["precision"] == result["recall"] == result["f1"] == 0.5
    assert binary_metrics([], [])["f1"] == 0
    assert binary_metrics([False], [False])["precision"] == 0


def test_metrics_reject_missing_predictions():
    with pytest.raises(ValueError):
        binary_metrics([True], [])


def test_set_metrics_and_latency_skip_empty():
    result = set_metrics({"a", "b"}, {"a", "c"})
    assert result["f1"] == 0.5
    assert summary_seconds([])["mean"] is None
    assert summary_seconds([3.0, 1.0, 2.0])["p50"] == 2.0
