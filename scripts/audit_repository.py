"""Read-only publication audit of the Git index and every reachable historical blob.

Reports locations and rule names, never secret values or matching source lines.
This heuristic audit complements review; it is not a proof that all secrets are absent.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024 * 1024
FORBIDDEN_PARTS = {".venv", "node_modules", ".local", "__pycache__", ".pytest_cache", ".ruff_cache", "uploads", "data", "dist", "test-results", "playwright-report"}
SECRET_PATTERNS = {
    "private_key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "service_token": re.compile(rb"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|hf_[A-Za-z0-9]{24,})\b"),
    "env_credential": re.compile(rb"(?im)^(?:LLM_API_KEY|API_KEY|ACCESS_TOKEN|AUTH_TOKEN|PASSWORD)\s*=\s*['\"]?[A-Za-z0-9_-]{24,}"),
    "private_user_path": re.compile(rb"(?i)[A-Z]:[/\\]Users[/\\](?!Public\b|Default\b|<|\{|your[-_ ])[^/\\\s<>]+[/\\]"),
}


def git(root: Path, *arguments: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *arguments], stderr=subprocess.PIPE)


def forbidden_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    parts = normalized.casefold().split("/")
    name = parts[-1]
    return bool(set(parts) & FORBIDDEN_PARTS) or (
        (name == ".env" or name.startswith(".env.")) and name != ".env.example"
    ) or name.endswith((".gguf", ".db", ".sqlite", ".sqlite3", ".tsbuildinfo"))


def audit(root: Path) -> dict:
    root = root.resolve()
    index = git(root, "ls-files", "--stage", "-z").decode().split("\0")
    current = {}
    for entry in filter(None, index):
        metadata, path = entry.split("\t", 1)
        _, object_id, stage = metadata.split()
        if stage != "0":
            raise ValueError("Resolve merge conflicts before publication")
        current[path] = object_id
    history = git(root, "rev-list", "--objects", "--all").decode().splitlines()
    blobs = {}
    findings = []
    for path, object_id in current.items():
        blobs.setdefault(object_id, path)
        if forbidden_path(path):
            findings.append({"rule": "forbidden_tracked_path", "path": path, "scope": "index"})
    for line in history:
        object_id, _, path = line.partition(" ")
        if path and git(root, "cat-file", "-t", object_id).strip() == b"blob":
            blobs.setdefault(object_id, path)
            if forbidden_path(path):
                findings.append({"rule": "forbidden_historical_path", "path": path, "scope": "history"})
    # rev-list --objects chooses one path for a deduplicated blob. Enumerate each
    # reachable tree too, so a removed .env cannot hide behind identical content
    # that is still present under an allowed filename.
    revisions = git(root, "rev-list", "--all").decode().splitlines()
    forbidden_history = set()
    all_paths = set(current)
    for revision in revisions:
        paths = git(root, "ls-tree", "-r", "--name-only", "-z", revision).decode().split("\0")
        all_paths.update(path for path in paths if path)
        forbidden_history.update(path for path in paths if path and forbidden_path(path))
    for path in sorted(forbidden_history):
        findings.append({"rule": "forbidden_historical_path", "path": path, "scope": "history"})
    # Only compare project-local credential values. They are never included in reports.
    local_secret = dotenv_values(root / ".env").get("LLM_API_KEY", "") or ""
    secrets = [local_secret.encode()] if len(local_secret) >= 12 else []
    def sensitive_path(path: str) -> bool:
        value = path.encode()
        return any(pattern.search(value) for pattern in SECRET_PATTERNS.values()) or any(secret in value for secret in secrets)

    for path in all_paths:
        if sensitive_path(path):
            findings.append({"rule": "sensitive_filename", "path": path})
    for object_id, path in blobs.items():
        size = int(git(root, "cat-file", "-s", object_id))
        if size > MAX_BYTES:
            findings.append({"rule": "large_blob", "path": path, "bytes": size, "scope": "index_or_history"})
            continue
        data = git(root, "cat-file", "blob", object_id)
        if data.startswith((b"GGUF", b"SQLite format 3\x00")):
            findings.append({"rule": "model_or_database_signature", "path": path})
        for rule, pattern in SECRET_PATTERNS.items():
            if pattern.search(data):
                findings.append({"rule": rule, "path": path, "blob": object_id[:12]})
        if any(secret in data for secret in secrets):
            findings.append({"rule": "configured_local_secret", "path": path, "blob": object_id[:12]})
    for item in findings:
        if sensitive_path(item["path"]):
            item["path"] = "[redacted sensitive filename; sha256=" + hashlib.sha256(item["path"].encode()).hexdigest() + "]"
    unique = {json.dumps(item, sort_keys=True): item for item in findings}
    # Exclude the generated audit document itself from its own source fingerprint.
    fingerprint = "\n".join(f"{name}:{oid}" for name, oid in sorted(current.items()) if not name.endswith("repository-audit.json"))
    return {
        "status": "passed" if not unique else "failed", "head": git(root, "rev-parse", "HEAD").decode().strip(),
        "tracked_file_count": len(current), "historical_unique_blob_count": len(blobs),
        "historical_commits_checked": len(revisions),
        "index_manifest_sha256": hashlib.sha256(fingerprint.encode()).hexdigest(),
        "max_blob_bytes": MAX_BYTES, "actual_local_key_checked": bool(secrets),
        "findings": list(unique.values()),
        "limitations": ["Pattern-based audit is not a proof of absence of arbitrary secrets.", "Model training data and operating-system credential stores are not inspected.", "The generated audit report is excluded from its own manifest fingerprint."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit(ROOT)
    content = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
    print(content)
    raise SystemExit(0 if result["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
