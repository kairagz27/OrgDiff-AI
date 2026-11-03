import random

import pytest
from app.schemas import Finding
from sklearn.metrics import precision_recall_fscore_support

from evaluation.metrics import binary_metrics, summary_seconds
from evaluation.run import evidence_metrics, finding_metrics


def test_binary_metrics_agree_with_independent_sklearn_reference():
    generator = random.Random(731)
    for length in [1, 2, 5, 17, 100]:
        for _ in range(20):
            gold = [bool(generator.randrange(2)) for _ in range(length)]
            prediction = [bool(generator.randrange(2)) for _ in range(length)]
            result = binary_metrics(gold, prediction)
            reference = precision_recall_fscore_support(gold, prediction, average="binary", zero_division=0)
            assert (result["precision"], result["recall"], result["f1"]) == pytest.approx(reference[:3])
            assert sum(result[key] for key in ["true_positives", "false_positives", "false_negatives", "true_negatives"]) == length


@pytest.mark.parametrize("bad", [None, "false", 0, 1])
def test_missing_or_coerced_labels_cannot_silently_count_as_negative(bad):
    with pytest.raises(ValueError, match="bool"):
        binary_metrics([bad], [False])


def test_even_sample_median_is_not_lower_middle_observation():
    assert summary_seconds([1, 9, 3, 5])["p50"] == 4
    with pytest.raises(ValueError):
        summary_seconds([float("nan")])


def test_finding_assignment_uses_maximum_cardinality_not_greedy_order():
    findings = [Finding(category="ADDED_FUNCTION", title="First", explanation="Test", after_responsibility_ids=["a"]),
                Finding(category="ADDED_FUNCTION", title="Second", explanation="Test", after_responsibility_ids=["b"])]
    labels = [{"category": "ADDED_FUNCTION"}, {"category": "ADDED_FUNCTION", "after_id": "a"}]
    assert finding_metrics(findings, labels)["f1"] == 1
    assert finding_metrics(list(reversed(findings)), labels)["f1"] == 1
    duplicate = finding_metrics(findings + [findings[0]], labels)
    assert duplicate["true_positives"] == 2 and duplicate["false_positives"] == 1


def test_empty_evidence_does_not_claim_perfect_validity():
    result = evidence_metrics([], [])
    assert result["valid_reference_fraction"] is None
