"""Run honest synthetic regression metrics against the production pipeline.

Usage: python -m evaluation.run [--hybrid] [--llm-extraction]
The answer keys are read only by this evaluator, never by product code or prompts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

from app.analysis import compare_snapshots
from app.config import Settings
from app.extraction import extract_snapshot, normalize, validate_references
from app.ingestion import ingest_bytes
from app.llm import get_provider
from app.matching import MATCH_THRESHOLD, match_responsibilities, pair_similarity
from scipy.sparse import csr_array
from scipy.sparse.csgraph import maximum_bipartite_matching

from evaluation.metrics import binary_metrics, set_metrics, summary_seconds

ROOT = Path(__file__).resolve().parents[1]


def finding_matches(finding: Any, expected: dict[str, str]) -> bool:
    if finding.category.value != expected["category"]:
        return False
    if expected.get("before_id") not in (None, *finding.before_responsibility_ids):
        return False
    if expected.get("after_id") not in (None, *finding.after_responsibility_ids):
        return False
    haystack = " ".join(
        [finding.title, finding.department, finding.before, finding.after, finding.explanation]
    )
    return not expected.get("text_contains") or expected["text_contains"] in haystack


def finding_metrics(findings: list[Any], labels: list[dict[str, str]]) -> dict[str, Any]:
    edges = [[finding_matches(finding, label) for finding in findings] for label in labels]
    assignment = maximum_bipartite_matching(csr_array(edges, dtype=bool), perm_type="column") if labels and findings else [-1] * len(labels)
    used: set[int] = {int(index) for index in assignment if index >= 0}
    matched: set[str] = set()
    missing = []
    for index, label in enumerate(labels):
        candidate = assignment[index]
        if candidate < 0:
            missing.append(label)
        else:
            matched.add(f"expected:{index}")
    extras = [
        finding.model_dump(mode="json") for i, finding in enumerate(findings) if i not in used
    ]
    predicted = matched | {f"extra:{i}" for i in range(len(extras))}
    result = set_metrics({f"expected:{i}" for i in range(len(labels))}, predicted)
    result.update(missed_findings=missing, extra_findings=extras, finding_count=len(findings))
    return result


def evidence_metrics(findings: list[Any], blocks: list[Any]) -> dict[str, Any]:
    references = [ref for finding in findings for ref in finding.evidence]
    valid = 0
    for reference in references:
        try:
            validate_references([reference], blocks)
            valid += 1
        except ValueError:
            pass
    return {
        "reference_count": len(references),
        "valid_reference_count": valid,
        "valid_reference_fraction": valid / len(references) if references else None,
        "findings_with_evidence_fraction": sum(bool(f.evidence) for f in findings) / len(findings)
        if findings
        else None,
    }


def entity_keys(snapshot: Any) -> set[str]:
    return (
        {"department:" + normalize(item.name) for item in snapshot.departments}
        | {"position:" + normalize(item.title) for item in snapshot.positions}
        | {"responsibility:" + normalize(item.title) for item in snapshot.responsibilities}
    )


def run(include_hybrid: bool = False, include_extraction: bool = False) -> dict[str, Any]:
    cases = json.loads((ROOT / "evaluation/matching_cases.json").read_text(encoding="utf-8"))
    labels = json.loads((ROOT / "evaluation/ground_truth.json").read_text(encoding="utf-8"))
    report: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset_ids": [cases["dataset_id"], labels["dataset_id"]],
        "python": platform.python_version(),
        "platform": platform.system(),
        "threshold": MATCH_THRESHOLD,
        "package_versions": {
            package: version(package)
            for package in ("numpy", "scikit-learn", "pydantic", "httpx", "python-docx")
        },
        "input_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in (
                "demo/sever_before.json",
                "demo/sever_after.json",
                "demo/qwen_smoke.docx",
                "evaluation/matching_cases.json",
                "evaluation/ground_truth.json",
                "evaluation/extraction_ground_truth.json",
            )
        },
        "implementation_sha256": {
            name: hashlib.sha256((ROOT / "backend/app" / name).read_bytes()).hexdigest()
            for name in ("matching.py", "analysis.py", "extraction.py", "llm.py", "schemas.py")
        },
        "limitations": [
            "Tiny manually authored synthetic regression set, not a held-out production benchmark.",
            "Pairwise baseline TF-IDF fits the two compared texts; corpus matching fits both complete snapshots.",
            "Evidence validity is exact source/quote verification, not semantic entailment.",
            "Hybrid candidate retrieval inspects only a bounded lexical shortlist and may miss translations.",
        ],
        "methods": {},
    }
    settings = Settings()
    provider = get_provider(settings)
    health = provider.health()
    report["local_model"] = {
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "context_size": settings.llm_context_size,
        "max_output_tokens": settings.llm_max_output_tokens,
        "available": health["available"],
        "model_available": health["model_available"],
    }
    blocks = []
    snapshots = {}
    ingestion_started = time.perf_counter()
    for side in ("before", "after"):
        path = ROOT / f"demo/sever_{side}.json"
        source = ingest_bytes(path.read_bytes(), path.name, f"benchmark-{side}")
        blocks.extend(source)
        snapshots[side] = extract_snapshot(source, side)
    report["structured_ingestion_seconds"] = time.perf_counter() - ingestion_started
    report["structured_entity_counts"] = {
        side: {
            "departments": len(snap.departments),
            "positions": len(snap.positions),
            "responsibilities": len(snap.responsibilities),
        }
        for side, snap in snapshots.items()
    }
    methods = ["exact", "tfidf"] + (["hybrid"] if include_hybrid else [])
    for method in methods:
        print(f"Evaluating {method}…", flush=True)
        if method == "hybrid" and not (health["available"] and health["model_available"]):
            report["methods"][method] = {
                "status": "skipped",
                "reason": "Configured local model unavailable",
                "pair_metrics": None,
            }
            continue
        started = time.perf_counter()
        method_provider = provider if method == "hybrid" else None
        scores, guesses = [], []
        try:
            for case in cases["cases"]:
                score = pair_similarity(case["before"], case["after"], method, method_provider)
                scores.append(score)
                guesses.append(score >= MATCH_THRESHOLD)
                print(f"  {case['id']}: {score:.3f}", flush=True)
            pair_metrics = binary_metrics([case["equivalent"] for case in cases["cases"]], guesses)
            errors = [
                {
                    "id": case["id"],
                    "expected": case["equivalent"],
                    "predicted": guess,
                    "similarity": score,
                }
                for case, guess, score in zip(cases["cases"], guesses, scores, strict=True)
                if case["equivalent"] != guess
            ]
            # Exercise the production corpus candidate matcher separately from isolated pairs.
            matches = match_responsibilities(
                snapshots["before"].responsibilities,
                snapshots["after"].responsibilities,
                method,
                method_provider,
            )
            expected_pairs = {"|".join(pair) for pair in labels["matching_pairs"]}
            predicted_pairs = {
                f"{match.before_id}|{match.after_id}"
                for match in matches
                if match.after_id and match.score >= MATCH_THRESHOLD
            }
            corpus_metrics = set_metrics(expected_pairs, predicted_pairs)
            corpus_metrics["predicted_pairs"] = sorted(predicted_pairs)
            findings = compare_snapshots(
                snapshots["before"], snapshots["after"], method, method_provider
            )
            report["methods"][method] = {
                "status": "completed",
                "elapsed_seconds": time.perf_counter() - started,
                "pair_metrics": pair_metrics,
                "pair_errors": errors,
                "corpus_matching_metrics": corpus_metrics,
                "finding_metrics": finding_metrics(findings, labels["partial_findings"]),
                "evidence": evidence_metrics(findings, blocks),
            }
        except (ValueError, RuntimeError) as exc:
            # Failure is explicit; partial predictions are never promoted to a complete score.
            report["methods"][method] = {
                "status": "failed",
                "reason": str(exc),
                "elapsed_seconds": time.perf_counter() - started,
                "pair_metrics": None,
                "completed_pair_count": len(scores),
            }
    if not include_hybrid:
        report["methods"]["hybrid"] = {
            "status": "skipped",
            "reason": "Run with --hybrid to use real local Qwen",
            "pair_metrics": None,
        }
    report["methods"]["embeddings"] = {
        "status": "not_installed",
        "reason": "No extra model downloaded; optional future experiment",
        "pair_metrics": None,
    }

    complete_before = snapshots["before"].model_copy(update={"coverage": "complete"})
    complete_after = snapshots["after"].model_copy(update={"coverage": "complete"})
    complete_findings = compare_snapshots(complete_before, complete_after, "tfidf")
    assumption = labels["complete_coverage_expectation"]
    report["coverage_regression"] = {
        "method": "tfidf",
        "before_coverage": "complete",
        "after_coverage": "complete",
        "removed_archive_found": any(
            finding_matches(
                f, {"category": assumption["category"], "before_id": assumption["before_id"]}
            )
            for f in complete_findings
        ),
        "added_quality_found": any(
            finding_matches(
                f, {"category": assumption["added_category"], "after_id": assumption["after_id"]}
            )
            for f in complete_findings
        ),
    }

    report["llm_extraction"] = {
        "status": "skipped",
        "reason": "Run with --llm-extraction for real DOCX extraction",
        "metrics": None,
    }
    if include_extraction:
        if not (health["available"] and health["model_available"]):
            report["llm_extraction"]["reason"] = "Configured local model unavailable"
        else:
            started = time.perf_counter()
            try:
                path = ROOT / "demo/qwen_smoke.docx"
                smoke_blocks = ingest_bytes(path.read_bytes(), path.name, "benchmark-smoke")
                extracted = extract_snapshot(smoke_blocks, "before", provider)
                # Fixed-span annotations are separate from source documents.
                extraction_truth = json.loads(
                    (ROOT / "evaluation/extraction_ground_truth.json").read_text(encoding="utf-8")
                )
                expected_entities = {
                    item["kind"] + ":" + normalize(item["text"])
                    for item in extraction_truth["entities"]
                }
                report["llm_extraction"] = {
                    "status": "completed",
                    "elapsed_seconds": time.perf_counter() - started,
                    "metrics": set_metrics(expected_entities, entity_keys(extracted)),
                    "predicted_entities": sorted(entity_keys(extracted)),
                    "warnings": extracted.warnings,
                    "source_reference_count": sum(
                        len(e.source_references)
                        for e in [
                            *extracted.departments,
                            *extracted.positions,
                            *extracted.responsibilities,
                        ]
                    ),
                }
            except (ValueError, RuntimeError) as exc:
                report["llm_extraction"] = {
                    "status": "failed",
                    "reason": str(exc),
                    "metrics": None,
                    "elapsed_seconds": time.perf_counter() - started,
                }
    report["inference_latency_seconds"] = summary_seconds(provider.latencies)
    return report


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Reproducible synthetic evaluation",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "These are measured synthetic regression results, not production accuracy claims.",
        "",
        "| Method | Status | Pair precision | Pair recall | Pair F1 | FP | FN | Total seconds |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for method, result in report["methods"].items():
        metrics = result.get("pair_metrics")
        if metrics:
            lines.append(
                f"| {method} | {result['status']} | {metrics['precision']:.3f} | {metrics['recall']:.3f} | {metrics['f1']:.3f} | {metrics['false_positives']} | {metrics['false_negatives']} | {result['elapsed_seconds']:.3f} |"
            )
        else:
            lines.append(f"| {method} | {result['status']} | — | — | — | — | — | — |")
    lines += [
        "",
        "Full pair errors, corpus matching, finding metrics, evidence checks, extraction metrics, coverage regressions and inference latency are in [latest.json](latest.json).",
        "",
        "## Interpretation",
        "",
    ]
    lines += [f"- {item}" for item in report["limitations"]]
    lines += [
        "",
        f"Real inference latency summary: `{json.dumps(report['inference_latency_seconds'])}`.",
        "",
        f"Real DOCX extraction status: **{report['llm_extraction']['status']}**.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hybrid", action="store_true")
    parser.add_argument("--llm-extraction", action="store_true")
    arguments = parser.parse_args()
    result = run(arguments.hybrid, arguments.llm_extraction)
    destination = ROOT / "evaluation/results"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "latest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (destination / "latest.md").write_text(markdown(result), encoding="utf-8")
    print(f"Wrote {destination / 'latest.json'}", flush=True)
