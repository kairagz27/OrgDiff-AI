import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows local model launcher")
def test_launcher_generates_and_reuses_key_without_printing_it(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    original = Path(__file__).resolve().parents[2] / "scripts/start-model.ps1"
    shutil.copyfile(original, scripts / "start-model.ps1")
    (tmp_path / "model.gguf").write_bytes(b"synthetic fixture")
    (tmp_path / "server.exe").write_bytes(b"synthetic fixture")
    (tmp_path / ".env").write_text("LLM_API_KEY=\nUNCHANGED_SETTING=keep-me\n", encoding="utf-8")
    runner = tmp_path / "check-launcher.ps1"
    runner.write_text(r'''$ErrorActionPreference = 'Stop'
function Get-NetTCPConnection { return $null }
function Start-Process { param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,[switch]$PassThru,$RedirectStandardOutput,$RedirectStandardError)
    $global:capturedModelArguments = $ArgumentList
    return [PSCustomObject]@{ Id = 12345 }
}
$env:LLM_API_KEY = ''
$launcher = Join-Path $PSScriptRoot 'scripts/start-model.ps1'
& $launcher -ModelPath (Join-Path $PSScriptRoot 'model.gguf') -ServerPath (Join-Path $PSScriptRoot 'server.exe')
$first = $env:LLM_API_KEY
if ($first -notmatch '^[a-f0-9]{64}$') { throw 'Invalid generated key format' }
if ($global:capturedModelArguments -notcontains '--api-key') { throw 'Missing key argument' }
if ($global:capturedModelArguments -notcontains $first) { throw 'Wrong key argument' }
& $launcher -ModelPath (Join-Path $PSScriptRoot 'model.gguf') -ServerPath (Join-Path $PSScriptRoot 'server.exe')
if ($first -ne $env:LLM_API_KEY) { throw 'Existing key was replaced' }
$content = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '.env'))
if (!$content.Contains('UNCHANGED_SETTING=keep-me')) { throw 'Existing configuration lost' }
if (!$content.Contains('LLM_API_KEY=' + $first)) { throw 'Key was not persisted' }
Write-Output 'Launcher key lifecycle passed'
''', encoding="utf-8")
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(runner)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    secret = next(line.partition("=")[2] for line in (tmp_path / ".env").read_text().splitlines() if line.startswith("LLM_API_KEY="))
    assert secret not in result.stdout + result.stderr
    assert "Launcher key lifecycle passed" in result.stdout
