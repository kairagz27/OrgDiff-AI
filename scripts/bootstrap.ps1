param([string]$Python = 'py', [string]$Pnpm = 'pnpm')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
Set-Location $taskRoot
if (!(Test-Path '.venv/Scripts/python.exe')) {
    & $Python -m venv .venv
    if ($LASTEXITCODE) { throw 'Python 3.11+ is required. Pass -Python path/to/python.exe.' }
}
& '.venv/Scripts/python.exe' -m pip install 'pip==26.3'
if ($LASTEXITCODE) { throw 'Local package installer update failed.' }
& '.venv/Scripts/python.exe' -m pip install -r requirements.lock.txt
if ($LASTEXITCODE) { throw 'Backend dependency installation failed.' }
& '.venv/Scripts/python.exe' -m pip install -e . --no-deps
if ($LASTEXITCODE) { throw 'Backend package installation failed.' }
Push-Location frontend
try { & $Pnpm install --frozen-lockfile; if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' } } finally { Pop-Location }
Write-Output 'Ready. Copy .env.example to .env, set existing model paths, then run scripts/start-model.ps1 and scripts/start.ps1.'
