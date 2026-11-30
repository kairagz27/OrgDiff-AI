"""Fresh control-flow regressions, not a new model-quality or held-out dataset."""

import json

import numpy as np
import pytest
from app.extraction import normalize
from app.matching import PairDecision, match_responsibilities, pair_similarity
from app.schemas import Responsibility
from pydantic import ValidationError

ORDERED_WORKFLOW = "In this order: check panel; seal panel; check panel; unseal panel; check panel."
REORDERED_WORKFLOW = (
    "In this order: check panel; unseal panel; check panel; seal panel; check panel."
)


class ControlledDecision:
    """Explicit unit-test provider; observes routing without claiming Qwen accuracy."""

    def __init__(self, *, needs_review):
        self.needs_review = needs_review
        self.calls = []

    def generate_json(self, system, prompt, schema):
        self.calls.append(json.loads(prompt))
        return PairDecision(
            equivalent=False,
            conflict=False,
            needs_review=self.needs_review,
            explanation="Controlled unit-test outcome for a non-identical workflow.",
        )


class MustNotCall:
    def generate_json(self, *args):
        raise AssertionError("An exact normalized match should not use model inference")


@pytest.mark.parametrize("needs_review", [True, False])
def test_feature_collision_is_adjudicated_instead_of_accepted_as_exact(needs_review):
    # char_wb bags and word-bigram multisets collide, despite different step order.
    assert normalize(ORDERED_WORKFLOW) != normalize(REORDERED_WORKFLOW)
    assert pair_similarity(ORDERED_WORKFLOW, REORDERED_WORKFLOW, "tfidf") > 0.999999
    assert pair_similarity(ORDERED_WORKFLOW, REORDERED_WORKFLOW, "exact") == 0
    provider = ControlledDecision(needs_review=needs_review)
    match = match_responsibilities(
        [Responsibility(id="old", title=ORDERED_WORKFLOW)],
        [Responsibility(id="new", title=REORDERED_WORKFLOW)],
        "hybrid",
        provider,
    )[0]
    assert len(provider.calls) == 1
    assert match.after_id is None and match.score == 0
    assert match.needs_review is needs_review


def test_collision_cannot_bypass_an_exhausted_semantic_budget(monkeypatch):
    monkeypatch.setattr("app.matching.MAX_HYBRID_PAIRS", 0)
    match = match_responsibilities(
        [Responsibility(id="old", title=ORDERED_WORKFLOW)],
        [Responsibility(id="new", title=REORDERED_WORKFLOW)],
        "hybrid",
        MustNotCall(),
    )[0]
    assert match.after_id is None and match.score == 0
    assert match.needs_review and "лимит" in match.explanation


def test_exact_candidate_wins_a_lexical_tie_without_inference(monkeypatch):
    # A floating-point tie must not make candidate insertion order override exactness.
    monkeypatch.setattr("app.matching.similarity_matrix", lambda *args: np.ones((1, 2)))
    for candidates in (
        [
            Responsibility(id="collision", title=REORDERED_WORKFLOW),
            Responsibility(id="exact", title=ORDERED_WORKFLOW),
        ],
        [
            Responsibility(id="exact", title=ORDERED_WORKFLOW),
            Responsibility(id="collision", title=REORDERED_WORKFLOW),
        ],
    ):
        match = match_responsibilities(
            [Responsibility(id="old", title=ORDERED_WORKFLOW)],
            candidates,
            "hybrid",
            MustNotCall(),
        )[0]
        assert match.after_id == "exact"
        assert match.score == 1 and not match.needs_review


@pytest.mark.parametrize(
    "left,right",
    [
        ("Verify ﬁlter", "verify filter"),
        ("Құжатты тіркеу", "ҚҰЖАТТЫ ТІРКЕУ"),
        ("  Inspect   filter! ", "INSPECT filter"),
    ],
)
def test_unicode_and_whitespace_normalized_exact_fast_path_is_preserved(left, right):
    match = match_responsibilities(
        [Responsibility(id="old", title=left)],
        [Responsibility(id="new", title=right)],
        "hybrid",
        MustNotCall(),
    )[0]
    assert match.after_id == "new" and match.score == 1 and not match.needs_review


@pytest.mark.parametrize("method", ["exact", "tfidf"])
@pytest.mark.parametrize(
    "left,right", [("", " \t\n"), ("!!!", "???"), ("\u200b", "\u200b"), ("…", "！？")]
)
def test_empty_normalized_text_cannot_be_a_lexical_equivalence(left, right, method):
    assert normalize(left) == normalize(right) == ""
    assert pair_similarity(left, right, method) == 0


def test_punctuation_only_hybrid_pair_cannot_use_the_exact_shortcut():
    provider = ControlledDecision(needs_review=True)
    match = match_responsibilities(
        [Responsibility(id="old", title="!!!")],
        [Responsibility(id="new", title="???")],
        "hybrid",
        provider,
    )[0]
    assert len(provider.calls) == 1
    assert match.after_id is None and match.needs_review


@pytest.mark.parametrize("conflict,review", [(True, False), (False, True)])
def test_inconsistent_semantic_true_is_rejected_with_every_required_field(conflict, review):
    # Supplying all fields ensures the consistency validator itself is exercised.
    with pytest.raises(ValidationError, match="equivalent pair"):
        PairDecision(
            equivalent=True,
            conflict=conflict,
            needs_review=review,
            explanation="Controlled inconsistent response, not an incomplete JSON test.",
        )
