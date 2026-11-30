"""Exercise the running local app, including real Qwen inference (never a mock)."""
import argparse
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--keep", action="store_true", help="Keep synthetic projects for a live demonstration")
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "app-smoke.json")
    args = parser.parse_args()
    if urlparse(args.base_url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Only a loopback application URL is allowed")
    created = []
    result = {"mock_provider": False, "started_at": time.time()}
    with httpx.Client(base_url=args.base_url, timeout=30, trust_env=False) as client:
        def request(method, url, **kwargs):
            response = client.request(method, url, **kwargs)
            response.raise_for_status()
            return response

        def run_job(response):
            job_id = response.json()["id"]
            deadline = time.monotonic() + 900
            while time.monotonic() < deadline:
                job = request("GET", f"/api/jobs/{job_id}").json()
                if job["status"] == "failed":
                    raise RuntimeError(job["error"])
                if job["status"] == "completed":
                    return job
                time.sleep(0.5)
            raise TimeoutError("Application job did not finish in 15 minutes")

        try:
            result["app_health"] = request("GET", "/api/health").json()
            result["model_health"] = request("GET", "/api/llm/health").json()
            assert result["model_health"]["model_available"], "Configured Qwen model must be loaded"
            project_id = request("POST", "/api/projects/demo").json()["id"]
            created.append(project_id)
            project_url = f"/api/projects/{project_id}"
            for side in ("before", "after"):
                run_job(request("POST", project_url + "/extract", json={"side": side}))
            snapshots = request("GET", project_url + "/snapshots").json()
            # This verifier knows the fixtures are complete; imports themselves never assert completeness.
            for side, snapshot in snapshots.items():
                snapshot["coverage"] = "complete"
                request("PUT", project_url + f"/snapshots/{side}", json=snapshot)
            started = time.perf_counter()
            run_job(request("POST", project_url + "/analyze", json={"method": "hybrid"}))
            result["hybrid_analysis_seconds"] = round(time.perf_counter() - started, 3)
            findings = request("GET", project_url + "/findings").json()
            assert findings, "The synthetic reorganization must produce actual findings"
            documents = request("GET", project_url + "/documents").json()
            blocks = {b["id"]: b for d in documents for b in d["blocks"]}
            refs = [ref for finding in findings for ref in finding["evidence"]]
            assert refs and all(ref["quote"] in blocks[ref["block_id"]]["text"] for ref in refs)
            reviewed = request("PATCH", f"/api/findings/{findings[0]['id']}", json={"review_status": "confirmed", "review_note": "Проверка синтетического сценария демонстрации"}).json()
            assert reviewed["review_status"] == "confirmed"
            assert request("GET", project_url + "/export?format=json").json()["findings"]
            assert request("GET", project_url + "/export?format=csv").text.startswith("\ufeffcategory")
            assert request("GET", project_url + f"/documents/{documents[0]['id']}/download").status_code == 200
            result.update(project_id=project_id, finding_count=len(findings), categories=sorted({f["category"] for f in findings}),
                          verified_reference_count=len(refs), review_saved=True, json_export=True, csv_export=True)

            smoke_id = request("POST", "/api/projects", json={"name": "Qwen3 · Проверка DOCX", "description": "Реальное извлечение из синтетического DOCX через локальную модель"}).json()["id"]
            created.append(smoke_id)
            request("POST", f"/api/projects/{smoke_id}/documents", data={"side": "before"},
                    files={"file": ("qwen_smoke.docx", (ROOT / "demo/qwen_smoke.docx").read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
            started = time.perf_counter()
            run_job(request("POST", f"/api/projects/{smoke_id}/extract", json={"side": "before"}))
            snapshot = request("GET", f"/api/projects/{smoke_id}/snapshots").json()["before"]
            assert snapshot["departments"] and snapshot["positions"] and snapshot["responsibilities"]
            assert "qwen" in snapshot["extraction_method"]
            result["real_docx_extraction"] = {"project_id": smoke_id, "seconds": round(time.perf_counter() - started, 3),
                                               "departments": len(snapshot["departments"]), "positions": len(snapshot["positions"]),
                                               "responsibilities": len(snapshot["responsibilities"]), "warnings": snapshot["warnings"]}
            result["status"] = "passed"
        finally:
            if not args.keep:
                for project_id in created:
                    request("DELETE", f"/api/projects/{project_id}")
    result["total_seconds"] = round(time.time() - result["started_at"], 3)
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
