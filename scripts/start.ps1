param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
Set-Location $taskRoot
$taskPython = Join-Path $taskRoot '.venv/Scripts/python.exe'
if (!(Test-Path $taskPython)) { throw 'Run scripts/bootstrap.ps1 first.' }
if (!(Test-Path 'frontend/dist/index.html')) { throw 'Run scripts/frontend.ps1 build first.' }
& $taskPython -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Database migration failed.' }
& $taskPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port
