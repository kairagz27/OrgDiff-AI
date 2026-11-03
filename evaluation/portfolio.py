"""Sealed portfolio-v1 evaluation; scoring metadata never enters model prompts.

Run: python -X utf8 -m evaluation.portfolio --hybrid --output evaluation/results/portfolio-v1.json
The production threshold is frozen, and this module never updates production code or labels.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
from app.config import Settings
from app.extraction import normalize
from app.llm import get_provider
from app.matching import (
    MATCH_THRESHOLD,
    PairDecision,
    adjudicate_pair,
    match_responsibilities,
    negation_mismatch,
    pair_similarity,
    similarity_matrix,
)
from app.schemas import Responsibility
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from evaluation.metrics import binary_metrics, summary_seconds

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "evaluation/portfolio_v1"
DATASET_VERSION = "1.0.1"
SEALED_CASES_SHA256 = "cad0f5cf91fe0cd2ef78a20cb2991b674546021f2000b9e23d75899df291238f"
SEALED_COMMIT = "901b47c"
INITIAL_REPORT_SHA256 = "4d3cde5ccc350a767c643cf6fc8d5c7e767f58a6e29855bceb3a0fe2efec66f9"
FROZEN_THRESHOLD = 0.58
CATEGORIES = {"equivalent", "non_equivalent", "explicit_contradiction", "ambiguous"}


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_json(data: Any) -> str:
    return digest_bytes(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def pair_key(left: str, right: str) -> tuple[str, str]:
    """Equivalence/conflict labels are symmetric, so reverse duplicates also count."""
    return tuple(sorted((normalize(left), normalize(right))))


def validate_case(case: dict[str, Any]) -> None:
    for key in ("id", "family_id", "left", "right", "language", "rationale"):
        if not isinstance(case.get(key), str) or not case[key].strip():
            raise ValueError(f"Invalid nonempty case field: {key}")
    if case.get("split") not in {"development", "test"} or case.get("category") not in CATEGORIES:
        raise ValueError("Invalid case split/category")
    if not isinstance(case.get("required_context"), list):
        raise ValueError("required_context must be a list")
    expected = {
        "equivalent": (True, False),
        "non_equivalent": (False, False),
        "explicit_contradiction": (False, True),
        "ambiguous": (None, None),
    }[case["category"]]
    actual = (case.get("gold_equivalent"), case.get("gold_conflict"))
    if any(value is not None and type(value) is not bool for value in actual):
        raise ValueError("Gold labels must be strict booleans or null")
    if actual != expected or (case["category"] == "ambiguous" and not case["required_context"]):
        raise ValueError("Case labels disagree with category/ambiguity policy")


def audit_cases(cases: list[dict[str, Any]], split_policy: dict[str, Any]) -> dict[str, Any]:
    """Structural/overlap checks only: this does not run any predictive method."""
    for case in cases:
        validate_case(case)
    identifiers = [case["id"] for case in cases]
    duplicate_ids = sorted(key for key, count in Counter(identifiers).items() if count > 1)
    grouped: dict[tuple[str, str], list[str]] = defaultdict(list)
    for case in cases:
        grouped[pair_key(case["left"], case["right"])].append(case["id"])
    duplicate_pairs = [ids for ids in grouped.values() if len(ids) > 1]
    families: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        families[case["family_id"]].append(case)
    overlap = sorted(
        family for family, rows in families.items() if len({r["split"] for r in rows}) > 1
    )
    bad_families = sorted(
        family
        for family, rows in families.items()
        if len(rows) != 4 or {row["category"] for row in rows} != CATEGORIES
    )
    seed = split_policy["seed"]
    ordered = sorted(families, key=lambda family: digest_bytes(f"{seed}:{family}".encode()))
    declared_dev = set(split_policy["development_families"])
    declared_test = set(split_policy["test_families"])
    expected_dev = set(ordered[: len(declared_dev)])
    split_reproduced = (
        expected_dev == declared_dev and declared_test == set(families) - declared_dev
    )
    split_reproduced &= all(
        case["split"] == ("development" if case["family_id"] in declared_dev else "test")
        for case in cases
    )
    development_texts = {
        normalize(case[field])
        for case in cases
        if case["split"] == "development"
        for field in ("left", "right")
    }
    test_texts = {
        normalize(case[field])
        for case in cases
        if case["split"] == "test"
        for field in ("left", "right")
    }
    return {
        "status": "passed"
        if not (duplicate_ids or duplicate_pairs or overlap or bad_families)
        and split_reproduced
        and not development_texts.intersection(test_texts)
        else "failed",
        "case_count": len(cases),
        "family_count": len(families),
        "duplicate_case_ids": duplicate_ids,
        "normalized_pair_or_reverse_duplicates": duplicate_pairs,
        "family_split_overlap": overlap,
        "invalid_category_families": bad_families,
        "hash_split_reproduced": bool(split_reproduced),
        "development_test_identical_normalized_text_count": len(development_texts & test_texts),
        "split_counts": dict(Counter(case["split"] for case in cases)),
        "category_counts": dict(Counter(case["category"] for case in cases)),
    }


def production_gold_access_audit(root: Path) -> dict[str, Any]:
    findings = []
    files = sorted((root / "backend/app").rglob("*.py"))
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            if any(
                module == "evaluation" or module.startswith("evaluation.") for module in modules
            ):
                findings.append(
                    {
                        "path": path.relative_to(root).as_posix(),
                        "line": node.lineno,
                        "rule": "production_imports_evaluation",
                    }
                )
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(
                    token in node.value.casefold()
                    for token in (
                        "ground_truth",
                        "matching_cases.json",
                        "portfolio_v1",
                        "label_review",
                    )
                ):
                    findings.append(
                        {
                            "path": path.relative_to(root).as_posix(),
                            "line": node.lineno,
                            "rule": "production_mentions_gold_asset",
                        }
                    )
    return {
        "status": "passed" if not findings else "failed",
        "files_checked": len(files),
        "findings": findings,
        "limitation": "Static AST/string audit of visible source, not proof against arbitrary dynamic access.",
    }


def old_data_overlap(cases: list[dict[str, Any]], root: Path) -> dict[str, Any]:
    old_pairs = json.loads((root / "evaluation/matching_cases.json").read_text(encoding="utf-8"))[
        "cases"
    ]
    old_keys = {pair_key(case["before"], case["after"]) for case in old_pairs}
    old_pair_matches = [
        case["id"] for case in cases if pair_key(case["left"], case["right"]) in old_keys
    ]
    old_texts = {normalize(case[key]) for case in old_pairs for key in ("before", "after")}
    demo_texts = set()
    for path in sorted((root / "demo").glob("sever_*.json")):
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        for kind, fields in (
            ("departments", ("name", "description")),
            ("positions", ("title",)),
            ("responsibilities", ("title", "description")),
        ):
            demo_texts.update(
                normalize(entity[field])
                for entity in snapshot.get(kind, [])
                for field in fields
                if entity.get(field)
            )
    old_text_matches, demo_matches = [], []
    for case in cases:
        normalized = {normalize(case["left"]), normalize(case["right"])}
        if normalized & old_texts:
            old_text_matches.append(case["id"])
        if normalized & demo_texts:
            demo_matches.append(case["id"])
    return {
        "status": "passed"
        if not (old_pair_matches or old_text_matches or demo_matches)
        else "failed",
        "old_pair_or_reverse_duplicate_case_ids": old_pair_matches,
        "old_example_exact_normalized_text_case_ids": old_text_matches,
        "demo_exact_normalized_text_case_ids": demo_matches,
        "limitation": "Exact normalized overlap only; semantic/template similarity and unknown pretraining exposure are not ruled out.",
    }


def load_dataset(directory: Path = DATASET_DIR) -> tuple[dict[str, Any], dict[str, Any]]:
    path = directory / "cases.json"
    dataset = json.loads(path.read_text(encoding="utf-8"))
    seal = json.loads((directory / "label_review.json").read_text(encoding="utf-8"))
    if (
        dataset["version"] != DATASET_VERSION
        or digest_bytes(path.read_bytes()) != SEALED_CASES_SHA256
    ):
        raise ValueError("Dataset does not match the pre-prediction sealed release version/hash")
    for name, expected in seal["sha256_manifest"].items():
        if digest_bytes((directory / name).read_bytes()) != expected:
            raise ValueError(f"Sealed dataset manifest mismatch: {name}")
    audit = audit_cases(dataset["cases"], dataset["split_policy"])
    if audit["status"] != "passed" or audit["case_count"] != 96 or audit["family_count"] != 24:
        raise ValueError("Dataset structural or split audit failed")
    audit["seal_commit"] = SEALED_COMMIT
    audit["dataset_sha256"] = SEALED_CASES_SHA256
    audit["seal_manifest_sha256"] = digest_bytes((directory / "label_review.json").read_bytes())
    audit["second_review_sha256"] = digest_bytes((directory / "SECOND_REVIEW.md").read_bytes())
    audit["initial_sealed_at"] = seal["sealed_at_utc"]
    audit["resealed_at"] = seal.get("pre_benchmark_second_review", {}).get("resealed_at")
    audit["old_examples_and_demo"] = old_data_overlap(dataset["cases"], ROOT)
    audit["production_gold_access"] = production_gold_access_audit(ROOT)
    if any(
        audit[key]["status"] != "passed"
        for key in ("old_examples_and_demo", "production_gold_access")
    ):
        raise ValueError("Data leakage audit found a release-blocking overlap/access path")
    return dataset, audit


class FrozenDevelopmentTFIDF:
    """Inductive comparison variant: vocabulary and IDF are fit on development text only."""

    def __init__(self, development_cases: list[dict[str, Any]]):
        if not development_cases or any(
            case["split"] != "development" for case in development_cases
        ):
            raise ValueError("Fit accepts development cases only")
        self.fit_texts = [
            normalize(case[field]) for case in development_cases for field in ("left", "right")
        ]
        self.fit_texts_sha256 = digest_json(self.fit_texts)
        self.chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=False)
        self.words = TfidfVectorizer(
            analyzer="word", ngram_range=(1, 2), lowercase=False, token_pattern=r"(?u)\b\w+\b"
        )
        self.chars.fit(self.fit_texts)
        self.words.fit(self.fit_texts)

    def score(self, left: str, right: str) -> float:
        normalized = [normalize(left), normalize(right)]
        if normalized[0] == normalized[1] and normalized[0]:
            return 1.0
        if negation_mismatch(left, right):
            return 0.0
        char_vectors = self.chars.transform(normalized)
        word_vectors = self.words.transform(normalized)
        score = 0.65 * cosine_similarity(char_vectors[:1], char_vectors[1:])[0, 0]
        score += 0.35 * cosine_similarity(word_vectors[:1], word_vectors[1:])[0, 0]
        return float(np.clip(score, 0, 1))


class PromptAuditProvider:
    """Observe the actual production generate_json boundary; never persist raw prompts/reasoning."""

    def __init__(self, delegate: Any, cases: list[dict[str, Any]]):
        self.delegate = delegate
        self.allowed_texts = {case[field].strip() for case in cases for field in ("left", "right")}
        self.forbidden = [case["id"] for case in cases]
        for case in cases:
            for phrase in [case["rationale"], *case["required_context"]]:
                if len(phrase) >= 16 and not any(phrase in text for text in self.allowed_texts):
                    self.forbidden.append(phrase)
        self.events: list[dict[str, Any]] = []
        self.rejected_prompts: list[dict[str, str]] = []
        self.cache: dict[str, Any] = {}
        self.use_cache = False

    def health(self):
        return self.delegate.health()

    def generate_json(self, system: str, prompt: str, schema: Any):
        try:
            payload = json.loads(prompt)
            if not isinstance(payload, dict) or set(payload) not in (
                {"before", "after"},
                {"left", "right"},
            ):
                raise ValueError(
                    "Prompt metadata leak: only two responsibility-text keys are allowed"
                )
            if any(
                not isinstance(value, str) or value not in self.allowed_texts
                for value in payload.values()
            ):
                raise ValueError("Prompt contains content outside the allowed source-text set")
            serialized = json.dumps(payload, ensure_ascii=False)
            if any(secret in serialized for secret in self.forbidden):
                raise ValueError(
                    "Prompt contains case identifiers, rationale or required-context metadata"
                )
        except (ValueError, TypeError):
            self.rejected_prompts.append(
                {
                    "prompt_sha256": digest_bytes(prompt.encode()),
                    "status": "rejected_before_inference",
                }
            )
            raise
        fingerprint = digest_json(
            {"system": system, "prompt": prompt, "schema": schema.model_json_schema()}
        )
        event: dict[str, Any] = {
            "prompt_sha256": digest_bytes(prompt.encode()),
            "system_sha256": digest_bytes(system.encode()),
            "request_sha256": fingerprint,
            "input_keys": sorted(payload),
            "status": "started",
            "cache_hit": False,
        }
        started = time.perf_counter()
        try:
            if self.use_cache and fingerprint in self.cache:
                result = self.cache[fingerprint].model_copy(deep=True)
                event["cache_hit"] = True
            else:
                result = self.delegate.generate_json(system, prompt, schema)
                self.cache[fingerprint] = result.model_copy(deep=True)
            event["status"] = "completed"
            event["response_sha256"] = digest_json(result.model_dump(mode="json"))
            event["returned_fields"] = sorted(result.model_fields_set)
            return result
        except Exception:
            event["status"] = "failed"
            raise
        finally:
            event["elapsed_seconds"] = time.perf_counter() - started
            self.events.append(event)


def metric_with_accuracy(gold: list[bool], prediction: list[bool]) -> dict[str, Any]:
    result = binary_metrics(gold, prediction)
    result["accuracy"] = (
        sum(a == b for a, b in zip(gold, prediction, strict=True)) / len(gold) if gold else None
    )
    negatives = result["false_positives"] + result["true_negatives"]
    result["false_positive_rate"] = result["false_positives"] / negatives if negatives else None
    return result


def summarize_cases(cases: list[dict[str, Any]], outputs: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {output["id"]: output for output in outputs}
    determined = [case for case in cases if case["gold_equivalent"] is not None]
    ambiguous = [case for case in cases if case["gold_equivalent"] is None]
    completed = [case for case in cases if by_id.get(case["id"], {}).get("status") == "completed"]
    answered = [
        case
        for case in determined
        if by_id.get(case["id"], {}).get("status") == "completed"
        and not by_id[case["id"]].get("needs_review", False)
    ]
    result: dict[str, Any] = {
        "total_cases": len(cases),
        "determinate_cases": len(determined),
        "ambiguous_cases": len(ambiguous),
        "completed_cases": len(completed),
        "uncompleted_cases": len(cases) - len(completed),
        "determinate_answered_cases": len(answered),
        "determinate_abstained_cases": sum(
            by_id.get(case["id"], {}).get("status") == "completed"
            and by_id[case["id"]].get("needs_review", False)
            for case in determined
        ),
        "determinate_decision_coverage": len(answered) / len(determined) if determined else None,
        "binary_metric_policy": "Selective metrics exclude explicit review/failed cases; coverage and all-determinate accuracy retain the full denominator. Null gold never enters binary scoring.",
    }
    for task, key in (("equivalence", "equivalent"), ("conflict", "conflict")):
        eligible = [case for case in answered if type(by_id[case["id"]].get(key)) is bool]
        if eligible:
            result[task] = metric_with_accuracy(
                [case["gold_" + key] for case in eligible],
                [by_id[case["id"]][key] for case in eligible],
            )
            result[task]["correct_over_all_determinate"] = sum(
                case["gold_" + key] == by_id[case["id"]][key] for case in eligible
            ) / len(determined)
        else:
            result[task] = None
    ambiguous_done = [
        case for case in ambiguous if by_id.get(case["id"], {}).get("status") == "completed"
    ]
    reviews = sum(by_id[case["id"]].get("needs_review", False) for case in ambiguous_done)
    result["ambiguous_behavior"] = {
        "denominator": len(ambiguous),
        "completed": len(ambiguous_done),
        "flagged_for_review": reviews,
        "review_rate_all_ambiguous": reviews / len(ambiguous) if ambiguous else None,
        "forced_equivalent": sum(
            by_id[case["id"]].get("equivalent") is True for case in ambiguous_done
        ),
        "forced_non_equivalent": sum(
            by_id[case["id"]].get("equivalent") is False
            and not by_id[case["id"]].get("needs_review", False)
            for case in ambiguous_done
        ),
        "forced_conflict": sum(
            by_id[case["id"]].get("conflict") is True
            and not by_id[case["id"]].get("needs_review", False)
            for case in ambiguous_done
        ),
        "binary_accuracy": None,
    }
    return result


def error_records(
    cases: list[dict[str, Any]], outputs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_id = {case["id"]: case for case in cases}
    errors = []
    for output in outputs:
        case = by_id[output["id"]]
        reasons = []
        if output["status"] != "completed":
            reasons.append("inference_or_evaluation_failure")
        elif case["gold_equivalent"] is None:
            if not output.get("needs_review", False):
                reasons.append("ambiguous_pair_forced_decision")
        elif output.get("needs_review", False):
            reasons.append("abstained_on_determinate_pair")
        else:
            for task in ("equivalent", "conflict"):
                if type(output.get(task)) is bool and output[task] != case["gold_" + task]:
                    reasons.append(
                        task + "_false_positive" if output[task] else task + "_false_negative"
                    )
        if reasons:
            errors.append(
                {
                    "id": case["id"],
                    "family_id": case["family_id"],
                    "split": case["split"],
                    "category": case["category"],
                    "language": case["language"],
                    "reasons": reasons,
                }
            )
    return errors


def method_summary(
    cases: list[dict[str, Any]], outputs: list[dict[str, Any]], elapsed: float, protocol: str
) -> dict[str, Any]:
    completed = sum(output["status"] == "completed" for output in outputs)
    return {
        "status": "completed" if completed == len(cases) else "partial_or_failed",
        "protocol": protocol,
        "elapsed_seconds": elapsed,
        "completed_case_count": completed,
        "development": summarize_cases(
            [case for case in cases if case["split"] == "development"], outputs
        ),
        "test": summarize_cases([case for case in cases if case["split"] == "test"], outputs),
        "by_language_test": {
            language: summarize_cases(
                [
                    case
                    for case in cases
                    if case["split"] == "test" and case["language"] == language
                ],
                outputs,
            )
            for language in sorted({case["language"] for case in cases if case["split"] == "test"})
        },
        "by_category_test": {
            category: summarize_cases(
                [
                    case
                    for case in cases
                    if case["split"] == "test" and case["category"] == category
                ],
                outputs,
            )
            for category in sorted(CATEGORIES)
        },
        "errors": error_records(cases, outputs),
        "examples": outputs,
    }


def case_output(case: dict[str, Any]) -> dict[str, Any]:
    return {
        key: case[key]
        for key in (
            "id",
            "family_id",
            "split",
            "language",
            "category",
            "gold_equivalent",
            "gold_conflict",
        )
    } | {
        "left_sha256": digest_bytes(case["left"].encode()),
        "right_sha256": digest_bytes(case["right"].encode()),
    }


def evaluate_pairs(
    cases: list[dict[str, Any]],
    scorer: Any,
    protocol: str,
    provider: PromptAuditProvider | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    outputs = []
    for case in cases:
        item = case_output(case)
        point = time.perf_counter()
        event_start = len(provider.events) if provider else 0
        try:
            value = scorer(case["left"], case["right"])
            if isinstance(value, PairDecision):
                item.update(
                    equivalent=value.equivalent,
                    conflict=value.conflict,
                    needs_review=value.needs_review,
                    score=None,
                    returned_fields=sorted(value.model_fields_set),
                )
            elif isinstance(value, dict):
                item.update(value)
            else:
                item.update(
                    equivalent=value >= FROZEN_THRESHOLD,
                    conflict=None,
                    needs_review=False,
                    score=float(value),
                )
            item["status"] = "completed"
        except Exception as exc:
            item.update(
                status="failed",
                error_type=type(exc).__name__,
                equivalent=None,
                conflict=None,
                needs_review=None,
                score=None,
            )
        item["elapsed_seconds"] = time.perf_counter() - point
        if provider:
            events = provider.events[event_start:]
            item["request_sha256"] = [event["request_sha256"] for event in events]
            item["actual_model_calls"] = sum(not event["cache_hit"] for event in events)
            item["cached_decisions_used"] = sum(event["cache_hit"] for event in events)
        outputs.append(item)
        if provider and item["status"] == "failed":
            # No unbounded retry cascade after an unavailable/invalid model.
            break
    for case in cases[len(outputs) :]:
        outputs.append(
            case_output(case)
            | {
                "status": "not_run",
                "reason": "A preceding inference failed",
                "equivalent": None,
                "conflict": None,
                "needs_review": None,
                "score": None,
                "elapsed_seconds": 0.0,
            }
        )
    return method_summary(cases, outputs, time.perf_counter() - started, protocol)


def singleton_score(left: str, right: str, provider: PromptAuditProvider) -> dict[str, Any]:
    candidate = match_responsibilities(
        [Responsibility(id="query", title=left)],
        [Responsibility(id="candidate", title=right)],
        "hybrid",
        provider,
    )[0]
    return {
        "equivalent": bool(
            candidate.after_id
            and candidate.score >= FROZEN_THRESHOLD
            and not candidate.needs_review
        ),
        "conflict": candidate.conflict,
        "needs_review": candidate.needs_review,
        "score": candidate.score,
    }


def evaluate_retrieval(
    cases: list[dict[str, Any]], provider: PromptAuditProvider
) -> dict[str, Any]:
    started = time.perf_counter()
    families = defaultdict(list)
    for case in cases:
        if case["split"] == "test":
            families[case["family_id"]].append(case)
    examples = []
    for family_id, rows in sorted(families.items()):
        positive = next(row for row in rows if row["category"] == "equivalent")
        pool = sorted(rows, key=lambda row: digest_bytes(row["right"].encode()))
        candidate_ids = {f"candidate-{index}": row for index, row in enumerate(pool)}
        values = [Responsibility(id=key, title=row["right"]) for key, row in candidate_ids.items()]
        lexical = similarity_matrix([positive["left"]], [value.title for value in values], "tfidf")[
            0
        ]
        lexical_order = np.argsort(-lexical, kind="stable")
        positive_index = next(
            index for index, row in enumerate(pool) if row["id"] == positive["id"]
        )
        item = {
            "family_id": family_id,
            "split": "test",
            "positive_case_id": positive["id"],
            "candidate_case_ids": [row["id"] for row in pool],
            "positive_lexical_rank": int(np.where(lexical_order == positive_index)[0][0]) + 1,
            "status": "started",
        }
        event_start = len(provider.events)
        point = time.perf_counter()
        try:
            match = match_responsibilities(
                [Responsibility(id="query", title=positive["left"])], values, "hybrid", provider
            )[0]
            selected = candidate_ids.get(match.after_id)
            accepted = bool(selected and match.score >= FROZEN_THRESHOLD and not match.needs_review)
            item.update(
                status="completed",
                selected_case_id=selected["id"] if selected else None,
                selected_category=selected["category"] if selected else None,
                accepted=accepted,
                needs_review=match.needs_review,
                conflict=match.conflict,
                score=match.score,
                correct_positive_selected=accepted and selected["id"] == positive["id"],
                ambiguous_candidate_selected=accepted and selected["category"] == "ambiguous",
                abstained=not accepted,
            )
        except Exception as exc:
            item.update(
                status="failed",
                error_type=type(exc).__name__,
                correct_positive_selected=False,
                ambiguous_candidate_selected=False,
                abstained=True,
            )
        events = provider.events[event_start:]
        item.update(
            elapsed_seconds=time.perf_counter() - point,
            actual_model_calls=sum(not event["cache_hit"] for event in events),
            request_sha256=[event["request_sha256"] for event in events],
        )
        examples.append(item)
        if item["status"] == "failed":
            break
    count = len(families)
    complete = sum(item["status"] == "completed" for item in examples)
    return {
        "status": "completed" if complete == count else "partial_or_failed",
        "split": "test",
        "family_queries": count,
        "completed_queries": complete,
        "protocol": "Real production match_responsibilities: equivalent-pair left query, four family right variants; candidate order hashes text, not labels; each query has its own production top-three/36-call cap. No response cache used.",
        "label_boundary": "Only the authored equivalent pair independently labels its positive target. Other constructed cross-pairs are distractor probes, not independently labeled equivalence decisions; this is not full organization-diff accuracy.",
        "correct_positive_selected": sum(item["correct_positive_selected"] for item in examples),
        "top1_positive_target_rate": sum(item["correct_positive_selected"] for item in examples)
        / count
        if count
        else None,
        "abstained_or_uncompleted": sum(item["abstained"] for item in examples)
        + count
        - len(examples),
        "ambiguous_candidate_selected": sum(
            item["ambiguous_candidate_selected"] for item in examples
        ),
        "other_distractor_selected": sum(
            item.get("accepted", False)
            and not item["correct_positive_selected"]
            and not item["ambiguous_candidate_selected"]
            for item in examples
        ),
        "positive_in_lexical_top3": sum(item["positive_lexical_rank"] <= 3 for item in examples),
        "elapsed_seconds": time.perf_counter() - started,
        "examples": examples,
    }


def evaluation_phase_metadata(phase: str) -> dict[str, Any]:
    if phase not in {"reproduction", "post_contract_repair_repeat"}:
        raise ValueError("Unknown evaluation phase")
    initial_path = ROOT / "evaluation/results/portfolio-v1-initial.json"
    if phase == "post_contract_repair_repeat":
        if (
            not initial_path.is_file()
            or digest_bytes(initial_path.read_bytes()) != INITIAL_REPORT_SHA256
        ):
            raise ValueError("Original first-run artifact is missing or changed")
        if not {"equivalent", "conflict", "needs_review", "explanation"}.issubset(
            PairDecision.model_json_schema()["required"]
        ):
            raise ValueError(
                "Contract-repair repeat requires explicit decision fields without defaults"
            )
    return {
        "evaluation_phase": phase,
        "first_sealed_artifact": "evaluation/results/portfolio-v1-initial.json",
        "prior_report_sha256": INITIAL_REPORT_SHA256,
        "test_set_already_inspected": True,
        "holdout_status": "Post-inspection fixed-test reproduction; not a fresh independent holdout.",
        "declared_change_scope": (
            "Required conflict/needs_review output fields replace silent false defaults after an independent non-benchmark diagnostic. No prompt, threshold, weights, model or labels retuned."
            if phase == "post_contract_repair_repeat"
            else "Reproduction from the current source/configuration; inspect checksums before comparing with retained runs."
        ),
    }


def run(include_hybrid: bool, evaluation_phase: str = "reproduction") -> dict[str, Any]:
    if MATCH_THRESHOLD != FROZEN_THRESHOLD:
        raise ValueError("Production threshold changed after the portfolio protocol was frozen")
    dataset, audit = load_dataset()
    cases = dataset["cases"]
    source_paths = [
        "backend/app/matching.py",
        "backend/app/schemas.py",
        "backend/app/llm.py",
        "backend/app/analysis.py",
        "backend/app/extraction.py",
        "evaluation/portfolio.py",
        "evaluation/metrics.py",
    ]
    source_hashes = {name: digest_bytes((ROOT / name).read_bytes()) for name in source_paths}
    started = time.perf_counter()
    report: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "running",
        "dataset_id": dataset["dataset_id"],
        "dataset_version": dataset["version"],
        "threshold_frozen_before_test": FROZEN_THRESHOLD,
        "threshold_tuned_on_portfolio_cases": False,
        **evaluation_phase_metadata(evaluation_phase),
        "data_leakage_audit": audit,
        "source_sha256_before": source_hashes,
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.system(),
            "package_versions": {
                name: version(name)
                for name in ("numpy", "scipy", "scikit-learn", "pydantic", "httpx")
            },
        },
        "methods": {},
        "limitations": [
            "AI-assisted synthetic author labels, with an AI second review; no independent human/native-speaker validation.",
            "Family-correlated challenge cases; 96 pairs are not 96 independent real-company observations.",
            "No production accuracy, calibrated confidence, extraction accuracy or general multilingual coverage is established.",
            "Unknown pretraining contamination cannot be excluded.",
            "Test outputs are visible after this run; a future tuned rerun is not a fresh holdout.",
        ],
    }
    try:
        report["runtime"]["git_head"] = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip()
    except subprocess.SubprocessError:
        report["runtime"]["git_head"] = None
    frozen = FrozenDevelopmentTFIDF([case for case in cases if case["split"] == "development"])
    report["frozen_development_vectorizer"] = {
        "fit_case_ids": [case["id"] for case in cases if case["split"] == "development"],
        "fit_text_count": len(frozen.fit_texts),
        "fit_texts_sha256": frozen.fit_texts_sha256,
        "char_vocabulary_size": len(frozen.chars.vocabulary_),
        "word_vocabulary_size": len(frozen.words.vocabulary_),
        "test_fit_calls": 0,
        "weights": {"character": 0.65, "word": 0.35},
    }
    for name, scorer, protocol in (
        (
            "normalized_exact",
            lambda left, right: pair_similarity(left, right, "exact"),
            "Production normalized exact given-pair equivalence; no conflict detector or abstention.",
        ),
        (
            "tfidf_transductive_given_pair",
            lambda left, right: pair_similarity(left, right, "tfidf"),
            "Production pair TF-IDF fits vocabulary/IDF on both compared test texts, without labels. Transductive inference protocol, not a frozen training holdout.",
        ),
        (
            "tfidf_frozen_development",
            frozen.score,
            "Explicit inductive variant: fit vocabulary/IDF only on development texts, transform test; production 0.65 character/0.35 word mixture and negation guard, threshold unchanged.",
        ),
    ):
        print(f"Running {name}", flush=True)
        report["methods"][name] = evaluate_pairs(cases, scorer, protocol)
    if include_hybrid:
        settings = Settings()
        raw_provider = get_provider(settings)
        provider = PromptAuditProvider(raw_provider, cases)
        health = provider.health()
        report["local_model"] = {
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "context_size": settings.llm_context_size,
            "max_output_tokens": settings.llm_max_output_tokens,
            "seed": 42,
            "temperature": 0.1,
            "available": health["available"],
            "model_available": health["model_available"],
        }
        if health["available"] and health["model_available"]:
            print("Running real Qwen given-pair adjudication on 96 pairs", flush=True)
            direct = evaluate_pairs(
                cases,
                lambda left, right: adjudicate_pair(left, right, provider),
                "Real production adjudicate_pair, supplied pair only. Not candidate retrieval or complete hybrid pipeline.",
                provider,
            )
            report["methods"]["qwen_given_pair"] = direct
            if direct["status"] == "completed":
                print(
                    "Running production singleton matcher with identical-prompt response reuse",
                    flush=True,
                )
                provider.use_cache = True
                report["methods"]["production_singleton_cached"] = evaluate_pairs(
                    cases,
                    lambda left, right: singleton_score(left, right, provider),
                    "Actual production singleton-candidate hybrid matcher including its exact shortcut. Identical production prompts reuse this run's real Qwen decisions; cache hits are reported, not claimed as new inference. No full retrieval claim.",
                    provider,
                )
                provider.use_cache = False
                print("Running real production family retrieval on 18 test families", flush=True)
                report["production_family_retrieval"] = evaluate_retrieval(cases, provider)
            else:
                report["production_family_retrieval"] = {
                    "status": "not_run",
                    "reason": "Given-pair model evaluation failed; no cascading inference",
                }
        else:
            report["methods"]["qwen_given_pair"] = {
                "status": "failed",
                "reason": "Configured local model unavailable",
                "test": None,
            }
            report["production_family_retrieval"] = {
                "status": "not_run",
                "reason": "Configured local model unavailable",
            }
        report["prompt_audit"] = {
            "status": (
                "passed"
                if all(event["status"] == "completed" for event in provider.events)
                and not provider.rejected_prompts
                else "failed"
            )
            if provider.events or provider.rejected_prompts
            else "not_run",
            "allowed_input_keys": [["before", "after"], ["left", "right"]],
            "events": provider.events,
            "rejected_prompts": provider.rejected_prompts,
            "actual_model_calls": sum(not event["cache_hit"] for event in provider.events),
            "cache_hits": sum(event["cache_hit"] for event in provider.events),
            "raw_prompt_or_reasoning_persisted": False,
            "returned_fields_histogram": dict(
                Counter(
                    ",".join(event.get("returned_fields", []))
                    for event in provider.events
                    if event["status"] == "completed"
                )
            ),
        }
        report["real_inference_latency_seconds"] = summary_seconds(raw_provider.latencies)
    else:
        report["methods"]["qwen_given_pair"] = {
            "status": "not_requested",
            "reason": "Use --hybrid for required real local inference",
            "test": None,
        }
        report["production_family_retrieval"] = {"status": "not_requested"}
    report["source_sha256_after"] = {
        name: digest_bytes((ROOT / name).read_bytes()) for name in source_paths
    }
    report["source_changed_during_run"] = (
        report["source_sha256_before"] != report["source_sha256_after"]
    )
    required_status = [value["status"] for value in report["methods"].values()]
    if include_hybrid:
        required_status.append(report["production_family_retrieval"]["status"])
    report["status"] = (
        "passed"
        if not report["source_changed_during_run"]
        and all(status in {"completed", "not_requested"} for status in required_status)
        else "failed"
    )
    report["elapsed_seconds"] = time.perf_counter() - started
    return report


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Portfolio v1 measured evaluation",
        "",
        f"Generated: {report['generated_at']}. Dataset {report['dataset_version']}; status **{report['status']}**.",
        "",
        f"Phase: **{report.get('evaluation_phase', 'initial sealed run')}**. {report.get('holdout_status', '')}",
        "",
        "Synthetic family-disjoint challenge; selective metrics below exclude explicit abstentions and must be read with coverage. Ambiguous null labels are never binary negatives.",
        "",
        "| Method | Split | Binary eligible | Answered | Coverage | Equivalence P / R / F1 | Conflict F1 | Ambiguous review |",
        "| --- | --- | ---: | ---: | ---: | --- | ---: | --- |",
    ]
    for method, result in report["methods"].items():
        if result["status"] != "completed":
            lines.append(f"| {method} | — | — | — | — | {result['status']} | — | — |")
            continue
        for split in ("development", "test"):
            metrics = result[split]
            equiv = metrics["equivalence"]
            values = (
                f"{equiv['precision']:.3f} / {equiv['recall']:.3f} / {equiv['f1']:.3f}"
                if equiv
                else "not available"
            )
            conflict = metrics["conflict"]
            conflict_text = f"{conflict['f1']:.3f}" if conflict else "not supported"
            ambiguity = metrics["ambiguous_behavior"]
            lines.append(
                f"| {method} | {split} | {metrics['determinate_cases']} | {metrics['determinate_answered_cases']} | {metrics['determinate_decision_coverage']:.3f} | {values} | {conflict_text} | {ambiguity['flagged_for_review']}/{ambiguity['denominator']} |"
            )
    retrieval = report["production_family_retrieval"]
    lines.extend(["", "## Production retrieval probe", "", f"Status: **{retrieval['status']}**."])
    if retrieval["status"] == "completed":
        lines.extend(
            [
                f"Positive target selected: **{retrieval['correct_positive_selected']}/{retrieval['family_queries']}**. Abstained/uncompleted: **{retrieval['abstained_or_uncompleted']}**. Ambiguous distractor selected: **{retrieval['ambiguous_candidate_selected']}**. Other distractor selected: **{retrieval['other_distractor_selected']}**.",
                "",
                retrieval["label_boundary"],
            ]
        )
    lines.extend(
        [
            "",
            "Per-example predictions/errors, exact denominators, language/category breakdowns, source/dataset checksums, timing and hashed prompt audit are in the adjacent JSON report. No result is a production accuracy claim.",
            "",
            "## Limits",
            "",
        ]
    )
    lines.extend("- " + limitation for limitation in report["limitations"])
    if "real_inference_latency_seconds" in report:
        lines.extend(
            [
                "",
                f"Actual inference latency (seconds): `{json.dumps(report['real_inference_latency_seconds'])}`.",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hybrid", action="store_true")
    parser.add_argument(
        "--evaluation-phase",
        choices=["reproduction", "post_contract_repair_repeat"],
        default="reproduction",
    )
    parser.add_argument("--output", type=Path, default=Path("evaluation/results/portfolio-v1.json"))
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    try:
        report = run(args.hybrid, args.evaluation_phase)
    except Exception as exc:
        report = {
            "status": "failed",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "generated_at": datetime.now(UTC).isoformat(),
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if "methods" in report:
        output.with_suffix(".md").write_text(markdown(report), encoding="utf-8")
    print(f"Portfolio evaluation {report['status']}: {output}", flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
