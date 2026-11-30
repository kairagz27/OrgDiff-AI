"""Regression tests for configured launchers and the advertised upload boundary."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from app.config import Settings
from app.main import create_app
from app.models import Document
from fastapi.testclient import TestClient
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]


def run_launcher(tmp_path, *, settings=None, environment=None, port=None):
    project = tmp_path / "project with spaces"
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts/start-model.ps1", scripts / "start-model.ps1")
    model = project / "Модель Qwen 8B.gguf"
    model.write_bytes(b"synthetic fixture, never loaded")
    server = project / "server.exe"
    server.write_bytes(b"synthetic fixture, never executed")
    values = {
        "QWEN_MODEL_PATH": model.as_posix(),
        "LLAMA_SERVER_PATH": server.as_posix(),
        "LLM_PROVIDER": "llamacpp",
        "LLM_BASE_URL": "http://127.0.0.1:8899/v1",
        "LLM_API_KEY": "synthetic-file-key",
        **(settings or {}),
    }
    (project / ".env").write_text(
        "".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8"
    )
    probe = project / "capture arguments.py"
    probe.write_text(
        "import json, os, sys\nfrom pathlib import Path\n"
        "Path(os.environ['ORGDIFF_TEST_ARGUMENTS']).write_text(json.dumps(sys.argv[1:]), encoding='utf-8')\n",
        encoding="utf-8",
    )
    runner = project / "check.ps1"
    runner.write_text(
        r"""$ErrorActionPreference = 'Stop'
function Get-NetTCPConnection { return $null }
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,[switch]$PassThru,$RedirectStandardOutput,$RedirectStandardError)
    if ($WindowStyle -ne 'Hidden') { throw 'The helper must remain hidden' }
    # Use a real native child to check Windows argv decoding, not the quoting helper itself.
    $capture = New-Object Diagnostics.ProcessStartInfo
    $capture.FileName = $env:ORGDIFF_TEST_PYTHON
    $capture.Arguments = '"' + (Join-Path $PSScriptRoot 'capture arguments.py') + '" ' + ($ArgumentList -join ' ')
    $capture.UseShellExecute = $false
    $capture.CreateNoWindow = $true
    $process = [Diagnostics.Process]::Start($capture)
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw 'Synthetic argument capture failed' }
    return [PSCustomObject]@{Id=12345}
}
$options = @{}
if ($env:ORGDIFF_TEST_PORT) { $options.Port = [int]$env:ORGDIFF_TEST_PORT }
& (Join-Path $PSScriptRoot 'scripts/start-model.ps1') @options
""",
        encoding="utf-8",
    )
    process_environment = os.environ.copy()
    for name in [
        *values,
        "LLM_MODEL",
        "LLM_CONTEXT_SIZE",
        "LLM_MAX_OUTPUT_TOKENS",
        "LLAMA_CUDA_DIR",
    ]:
        process_environment.pop(name, None)
    output = project / "arguments.json"
    process_environment.update(
        {"ORGDIFF_TEST_PYTHON": sys.executable, "ORGDIFF_TEST_ARGUMENTS": str(output)}
    )
    process_environment.update(environment or {})
    if port is not None:
        process_environment["ORGDIFF_TEST_PORT"] = str(port)
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(runner),
        ],
        env=process_environment,
        capture_output=True,
        text=True,
        timeout=20,
    )
    arguments = json.loads(output.read_text(encoding="utf-8")) if output.exists() else None
    return result, arguments, model


@pytest.mark.skipif(os.name != "nt", reason="Windows native process argument handling")
def test_launcher_uses_utf8_paths_and_configured_model_context_and_port(tmp_path):
    result, arguments, model = run_launcher(
        tmp_path, settings={"LLM_MODEL": "analysis-model", "LLM_CONTEXT_SIZE": "8192"}
    )
    assert result.returncode == 0, result.stderr
    assert arguments[arguments.index("--model") + 1] == model.as_posix()
    assert arguments[arguments.index("--alias") + 1] == "analysis-model"
    assert arguments[arguments.index("--ctx-size") + 1] == "8192"
    assert arguments[arguments.index("--port") + 1] == "8899"
    assert arguments[arguments.index("--host") + 1] == "127.0.0.1"


@pytest.mark.skipif(os.name != "nt", reason="Windows native process argument handling")
def test_launcher_preserves_opaque_legacy_key_and_process_environment_precedence(tmp_path):
    key = 'synthetic legacy key "--host 0.0.0.0" C:\\tokens\\'
    result, arguments, _ = run_launcher(
        tmp_path,
        settings={"LLM_MODEL": "file-model"},
        environment={"LLM_API_KEY": key, "LLM_MODEL": "process model"},
    )
    assert result.returncode == 0, result.stderr
    assert arguments[arguments.index("--api-key") + 1] == key
    assert arguments.count("--host") == 1
    assert arguments[arguments.index("--host") + 1] == "127.0.0.1"
    assert arguments[arguments.index("--alias") + 1] == "process model"
    assert key not in result.stdout + result.stderr


@pytest.mark.skipif(os.name != "nt", reason="Windows launcher")
@pytest.mark.parametrize(
    "settings",
    [
        {"LLM_PROVIDER": "ollama"},
        {"LLM_CONTEXT_SIZE": "999999"},
        {"LLM_CONTEXT_SIZE": "1024", "LLM_MAX_OUTPUT_TOKENS": "1800"},
        {"LLM_BASE_URL": "https://external.example/v1"},
        {"LLM_BASE_URL": "http://127.0.0.1:8899/arbitrary-path"},
    ],
)
def test_launcher_rejects_incompatible_configuration_before_starting_process(tmp_path, settings):
    result, arguments, _ = run_launcher(tmp_path, settings=settings)
    assert result.returncode != 0
    assert arguments is None


@pytest.mark.skipif(os.name != "nt", reason="Windows launcher")
def test_launcher_keeps_explicit_port_override_and_reports_mismatch(tmp_path):
    result, arguments, _ = run_launcher(tmp_path, port=9001)
    assert result.returncode == 0, result.stderr
    assert arguments[arguments.index("--port") + 1] == "9001"
    assert "differs from LLM_BASE_URL" in result.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows launcher")
def test_launcher_uses_ipv6_loopback_when_configured(tmp_path):
    result, arguments, _ = run_launcher(tmp_path, settings={"LLM_BASE_URL": "http://[::1]:8899/v1"})
    assert result.returncode == 0, result.stderr
    assert arguments[arguments.index("--host") + 1] == "::1"


def test_api_reports_actual_parser_limit_for_legacy_larger_setting(tmp_path):
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'limit.db'}",
        data_dir=tmp_path / "documents",
        worker_enabled=False,
        max_upload_mb=50,
    )
    app = create_app(settings, initialize_database=True)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert settings.max_upload_mb == 50  # Existing configuration remains loadable.
        assert client.get("/api/settings").json()["max_upload_mb"] == 20
        assert client.get("/api/health").json()["version"] == app.version


def test_effective_upload_limit_rejects_file_before_parsing_or_persistence(tmp_path, monkeypatch):
    from app import ingestion, main

    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 2 * 1024 * 1024)

    def must_not_parse(*args, **kwargs):
        raise AssertionError("Over-limit uploads must never reach the document parser")

    monkeypatch.setattr(ingestion, "ingest_bytes", must_not_parse)
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'limit.db'}",
        data_dir=tmp_path / "documents",
        worker_enabled=False,
        max_upload_mb=50,
    )
    app = create_app(settings, initialize_database=True)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        project = client.post("/api/projects", json={"name": "Synthetic cap test"}).json()
        response = client.post(
            f"/api/projects/{project['id']}/documents",
            data={"side": "before"},
            files={"file": ("large.pdf", b"x" * (2 * 1024 * 1024 + 1))},
        )
        assert response.status_code == 413
        assert client.get("/api/settings").json()["max_upload_mb"] == 2
        with app.state.sessions() as db:
            assert db.scalar(select(Document)) is None
        assert not list(settings.data_dir.glob("*"))
