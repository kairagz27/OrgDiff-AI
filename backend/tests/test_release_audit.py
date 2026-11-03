import subprocess

from scripts.audit_repository import audit


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def commit(root, message):
    git(root, "add", "-A")
    git(root, "-c", "user.name=Audit Test", "-c", "user.email=audit@example.invalid", "commit", "-m", message)


def test_audit_finds_deleted_historical_secret_without_echoing_value(tmp_path):
    git(tmp_path, "init")
    fake = "sk-proj-" + "X" * 40
    (tmp_path / ".env").write_text("API_KEY=" + fake, encoding="utf-8")
    commit(tmp_path, "Test credential history")
    (tmp_path / ".env").unlink()
    (tmp_path / "safe.txt").write_text("No credential", encoding="utf-8")
    commit(tmp_path, "Remove credential")
    result = audit(tmp_path)
    assert result["status"] == "failed"
    assert any(item["rule"] == "service_token" for item in result["findings"])
    assert any(item["rule"] == "forbidden_historical_path" for item in result["findings"])
    assert fake not in str(result)


def test_audit_includes_staged_model_and_allows_example_env(tmp_path):
    git(tmp_path, "init")
    (tmp_path / ".env.example").write_text("LLM_API_KEY=\n", encoding="utf-8")
    commit(tmp_path, "Safe configuration")
    assert audit(tmp_path)["status"] == "passed"
    (tmp_path / "renamed.bin").write_bytes(b"GGUF" + b"example")
    git(tmp_path, "add", "renamed.bin")
    result = audit(tmp_path)
    assert result["status"] == "failed"
    assert any(item["rule"] == "model_or_database_signature" for item in result["findings"])


def test_deleted_env_path_is_found_even_when_blob_is_deduplicated(tmp_path):
    git(tmp_path, "init")
    for name in [".env", ".env.example"]:
        (tmp_path / name).write_text("LLM_API_KEY=\n", encoding="utf-8")
    commit(tmp_path, "Identical fixture contents")
    (tmp_path / ".env").unlink()
    commit(tmp_path, "Remove private environment path")
    result = audit(tmp_path)
    assert any(item["rule"] == "forbidden_historical_path" and item["path"] == ".env" for item in result["findings"])


def test_sensitive_filename_is_detected_but_never_echoed(tmp_path):
    git(tmp_path, "init")
    fake = "sk-proj-" + "X" * 40
    (tmp_path / (fake + ".txt")).write_text("Safe body", encoding="utf-8")
    commit(tmp_path, "Synthetic filename fixture")
    result = audit(tmp_path)
    assert result["status"] == "failed"
    assert any(item["rule"] == "sensitive_filename" for item in result["findings"])
    assert fake not in str(result)
