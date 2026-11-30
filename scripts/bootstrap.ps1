param([string]$Python = '', [string]$Pnpm = '')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
Set-Location $taskRoot
if (!$Python) {
    $bundledPython = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    if (Test-Path $bundledPython) { $Python = $bundledPython } else { $Python = 'py' }
}
if (!(Test-Path '.venv/Scripts/python.exe')) {
    & $Python -m venv .venv
    if ($LASTEXITCODE) { throw 'Python 3.12+ is required. Pass -Python path/to/python.exe.' }
}
& '.venv/Scripts/python.exe' -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'
if ($LASTEXITCODE) { throw 'The pinned NumPy/SciPy dependencies require Python 3.12+. Recreate the project venv with a compatible interpreter.' }
& '.venv/Scripts/python.exe' -m pip install 'pip==26.3'
if ($LASTEXITCODE) { throw 'Local package installer update failed.' }
& '.venv/Scripts/python.exe' -m pip install -r requirements.lock.txt
if ($LASTEXITCODE) { throw 'Backend dependency installation failed.' }
& '.venv/Scripts/python.exe' -m pip install -e . --no-deps
if ($LASTEXITCODE) { throw 'Backend package installation failed.' }
if ($Pnpm) {
    Push-Location frontend
    try { & $Pnpm install --frozen-lockfile; if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' } } finally { Pop-Location }
} else {
    & (Join-Path $PSScriptRoot 'frontend.ps1') install --frozen-lockfile
}
Write-Output 'Ready. For the structured demo, run scripts/frontend.ps1 build, then scripts/start.ps1.'
Write-Output 'For optional local inference, see docs/LOCAL_MODEL_SETUP.md.'
