import json

import pytest
from app.matching import PairDecision, adjudicate_pair

from evaluation.portfolio import (
    FrozenDevelopmentTFIDF,
    PromptAuditProvider,
    audit_cases,
    digest_bytes,
    error_records,
    evaluate_pairs,
    evaluate_retrieval,
    old_data_overlap,
    production_gold_access_audit,
    singleton_score,
    summarize_cases,
    validate_case,
)


def example(category="equivalent", index=0, split="test", family="family-a"):
    labels = {
        "equivalent": (True, False),
        "non_equivalent": (False, False),
        "explicit_contradiction": (False, True),
        "ambiguous": (None, None),
    }
    equivalent, conflict = labels[category]
    return {
        "id": f"synthetic-case-{index}",
        "family_id": family,
        "split": split,
        "language": "en",
        "category": category,
        "left": f"Inspect cabinet {index} before each opening.",
        "right": f"Check cabinet {index} before each opening.",
        "gold_equivalent": equivalent,
        "gold_conflict": conflict,
        "rationale": f"Metadata rationale deliberately excluded from every model input {index}.",
        "required_context": ["Which additional scope is intended?"]
        if category == "ambiguous"
        else [],
    }


def output(case, equivalent=False, review=False, conflict=False):
    return {
        "id": case["id"],
        "status": "completed",
        "equivalent": equivalent,
        "conflict": conflict,
        "needs_review": review,
    }


def test_null_gold_is_never_a_binary_negative_and_abstention_has_full_denominator():
    cases = [example("equivalent", 1), example("non_equivalent", 2), example("ambiguous", 3)]
    predictions = [
        output(cases[0], review=True),
        output(cases[1], equivalent=True),
        output(cases[2], review=True),
    ]
    result = summarize_cases(cases, predictions)
    assert result["determinate_cases"] == 2
    assert result["determinate_decision_coverage"] == 0.5
    assert result["equivalence"]["sample_count"] == 1
    assert result["equivalence"]["false_positives"] == 1
    assert result["equivalence"]["correct_over_all_determinate"] == 0
    assert result["ambiguous_behavior"]["review_rate_all_ambiguous"] == 1
    assert result["ambiguous_behavior"]["binary_accuracy"] is None
    assert len(error_records(cases, predictions)) == 2


def test_partial_failures_do_not_disappear_from_coverage():
    cases = [example("equivalent", 1), example("non_equivalent", 2)]
    result = summarize_cases(cases, [output(cases[0], equivalent=True)])
    assert result["completed_cases"] == 1
    assert result["uncompleted_cases"] == 1
    assert result["determinate_decision_coverage"] == 0.5
    assert result["equivalence"]["correct_over_all_determinate"] == 0.5


@pytest.mark.parametrize("bad", ["false", 0, 1, None])
def test_case_validation_never_coerces_bad_gold(bad):
    case = example("equivalent")
    case["gold_equivalent"] = bad
    with pytest.raises(ValueError):
        validate_case(case)


def family_fixture():
    families = ["alpha", "beta"]
    seed = "unit-test-only-split"
    development = min(families, key=lambda family: digest_bytes(f"{seed}:{family}".encode()))
    cases = [
        example(
            category,
            index + family_index * 4,
            "development" if family == development else "test",
            family,
        )
        for family_index, family in enumerate(families)
        for index, category in enumerate(
            ("equivalent", "non_equivalent", "explicit_contradiction", "ambiguous")
        )
    ]
    policy = {
        "seed": seed,
        "development_families": [development],
        "test_families": [family for family in families if family != development],
    }
    return cases, policy


def test_leakage_structure_detects_reversed_normalized_duplicate_and_family_crossing():
    cases, policy = family_fixture()
    assert audit_cases(cases, policy)["status"] == "passed"
    cases[1]["left"], cases[1]["right"] = cases[0]["right"].upper(), cases[0]["left"]
    assert audit_cases(cases, policy)["normalized_pair_or_reverse_duplicates"]
    cases[0]["split"] = "test" if cases[1]["split"] == "development" else "development"
    assert audit_cases(cases, policy)["family_split_overlap"]


def test_frozen_tfidf_never_fits_test_text_or_labels(monkeypatch):
    import evaluation.portfolio as portfolio

    calls = []
    original_fit = portfolio.TfidfVectorizer.fit

    def fit_spy(instance, texts, *args, **kwargs):
        calls.append(list(texts))
        return original_fit(instance, texts, *args, **kwargs)

    monkeypatch.setattr(portfolio.TfidfVectorizer, "fit", fit_spy)
    development = [example(index=1, split="development")]
    model = FrozenDevelopmentTFIDF(development)
    before = dict(model.words.vocabulary_)
    model.score("Completely unseen xenon subject", "Another unseen zirconium duty")
    assert len(calls) == 2
    assert all("xenon" not in " ".join(call) for call in calls)
    assert before == model.words.vocabulary_
    with pytest.raises(ValueError, match="development"):
        FrozenDevelopmentTFIDF([example(split="test")])


class ExplicitTestProvider:
    """Only a unit-test fake; the release runner always obtains a real provider."""

    def __init__(self):
        self.calls = []

    def health(self):
        return {"available": True, "model_available": True}

    def generate_json(self, system, prompt, schema):
        self.calls.append(json.loads(prompt))
        return schema(
            equivalent=True, conflict=False, needs_review=False, explanation="Unit-test response."
        )


def test_prompt_guard_observes_production_boundary_and_persists_hashes_only():
    cases = [example()]
    delegate = ExplicitTestProvider()
    audited = PromptAuditProvider(delegate, cases)
    adjudicate_pair(cases[0]["left"], cases[0]["right"], audited)
    assert set(delegate.calls[0]) == {"before", "after"}
    serialized_events = json.dumps(audited.events)
    assert cases[0]["left"] not in serialized_events
    assert cases[0]["rationale"] not in serialized_events
    assert "request_sha256" in serialized_events
    for payload in (
        {"before": cases[0]["left"], "after": cases[0]["right"], "gold_equivalent": True},
        {"before": cases[0]["left"], "after": cases[0]["rationale"]},
    ):
        with pytest.raises(ValueError):
            audited.generate_json("test", json.dumps(payload), PairDecision)
    assert len(delegate.calls) == 1
    assert len(audited.rejected_prompts) == 2


def test_singleton_production_path_reuses_identical_real_response_and_exact_shortcut():
    case = example()
    identical = example(index=2)
    identical["right"] = identical["left"]
    delegate = ExplicitTestProvider()
    audited = PromptAuditProvider(delegate, [case, identical])
    adjudicate_pair(case["left"], case["right"], audited)
    audited.use_cache = True
    assert singleton_score(case["left"], case["right"], audited)["equivalent"]
    assert len(delegate.calls) == 1
    assert audited.events[-1]["cache_hit"] is True
    event_count = len(audited.events)
    assert singleton_score(identical["left"], identical["right"], audited)["equivalent"]
    assert len(audited.events) == event_count


def test_baseline_conflict_detector_is_not_invented():
    cases = [example("explicit_contradiction")]
    result = evaluate_pairs(cases, lambda left, right: 0.3, "unit-test score")
    assert result["test"]["conflict"] is None
    assert result["test"]["equivalence"]["true_negatives"] == 1


def test_production_retrieval_reports_ambiguous_selection_separately():
    rows = [
        example(category, index)
        for index, category in enumerate(
            ("equivalent", "non_equivalent", "explicit_contradiction", "ambiguous")
        )
    ]
    # All metadata stays outside the fake's observed production prompt.
    delegate = ExplicitTestProvider()
    audited = PromptAuditProvider(delegate, rows)
    result = evaluate_retrieval(rows, audited)
    assert result["family_queries"] == result["completed_queries"] == 1
    assert (
        result["correct_positive_selected"]
        + result["ambiguous_candidate_selected"]
        + result["other_distractor_selected"]
        + result["abstained_or_uncompleted"]
        == 1
    )
    assert all(set(call) == {"before", "after"} for call in delegate.calls)


def test_static_gold_access_audit_finds_imports_without_executing_them(tmp_path):
    folder = tmp_path / "backend/app"
    folder.mkdir(parents=True)
    (folder / "bad.py").write_text(
        "from evaluation import portfolio\npath = 'ground_truth.json'\n", encoding="utf-8"
    )
    result = production_gold_access_audit(tmp_path)
    assert result["status"] == "failed"
    assert {finding["rule"] for finding in result["findings"]} == {
        "production_imports_evaluation",
        "production_mentions_gold_asset",
    }


def test_old_dataset_audit_detects_reverse_pair_and_demo_overlap(tmp_path):
    (tmp_path / "evaluation").mkdir()
    (tmp_path / "demo").mkdir()
    case = example()
    (tmp_path / "evaluation/matching_cases.json").write_text(
        json.dumps({"cases": [{"before": case["right"], "after": case["left"]}]}), encoding="utf-8"
    )
    (tmp_path / "demo/sever_before.json").write_text(
        json.dumps({"responsibilities": [{"title": case["left"]}]}), encoding="utf-8"
    )
    result = old_data_overlap([case], tmp_path)
    assert result["status"] == "failed"
    assert result["old_pair_or_reverse_duplicate_case_ids"] == [case["id"]]
    assert result["demo_exact_normalized_text_case_ids"] == [case["id"]]


def test_cli_is_nonzero_and_writes_failure_when_required_hybrid_cannot_run(monkeypatch, tmp_path):
    import evaluation.portfolio as portfolio

    def unavailable(include_hybrid, evaluation_phase):
        assert include_hybrid
        assert evaluation_phase == "reproduction"
        raise RuntimeError("Unit-test configured model unavailable")

    monkeypatch.setattr(portfolio, "run", unavailable)
    destination = tmp_path / "failed.json"
    monkeypatch.setattr("sys.argv", ["portfolio", "--hybrid", "--output", str(destination)])
    assert portfolio.main() == 1
    assert json.loads(destination.read_text(encoding="utf-8"))["status"] == "failed"


def test_contract_repair_phase_requires_immutable_prior_artifact(monkeypatch, tmp_path):
    import evaluation.portfolio as portfolio

    monkeypatch.setattr(portfolio, "ROOT", tmp_path)
    folder = tmp_path / "evaluation/results"
    folder.mkdir(parents=True)
    artifact = folder / "portfolio-v1-initial.json"
    artifact.write_text('{"synthetic_prior":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="missing or changed"):
        portfolio.evaluation_phase_metadata("post_contract_repair_repeat")
    monkeypatch.setattr(
        portfolio, "INITIAL_REPORT_SHA256", portfolio.digest_bytes(artifact.read_bytes())
    )
    phase = portfolio.evaluation_phase_metadata("post_contract_repair_repeat")
    assert phase["test_set_already_inspected"] is True
    assert "not a fresh" in phase["holdout_status"]


def test_inference_failure_leaves_every_unattempted_example_visible():
    class FailingTestProvider(ExplicitTestProvider):
        def generate_json(self, system, prompt, schema):
            raise ValueError("Unit-test inference failure")

    cases = [example(index=1), example(index=2)]
    audited = PromptAuditProvider(FailingTestProvider(), cases)
    result = evaluate_pairs(
        cases,
        lambda left, right: adjudicate_pair(left, right, audited),
        "unit-test failure",
        audited,
    )
    assert [row["status"] for row in result["examples"]] == ["failed", "not_run"]
    assert result["status"] == "partial_or_failed"
    assert result["test"]["determinate_decision_coverage"] == 0
