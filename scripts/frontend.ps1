param([Parameter(ValueFromRemainingArguments=$true)][string[]]$PnpmArguments)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
$taskRuntime = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
$pnpmCommand = Get-Command pnpm -ErrorAction SilentlyContinue
Push-Location (Join-Path $taskRoot 'frontend')
try {
    if ($pnpmCommand) {
        & $pnpmCommand.Source @PnpmArguments
    } elseif (Test-Path (Join-Path $taskRuntime 'node_modules/pnpm/bin/pnpm.cjs')) {
        $env:PATH = "$(Join-Path $taskRuntime 'bin');$env:PATH"
        & (Join-Path $taskRuntime 'bin/node.exe') (Join-Path $taskRuntime 'node_modules/pnpm/bin/pnpm.cjs') @PnpmArguments
    } else {
        throw 'pnpm was not found. Install pnpm using its official instructions or use an existing Node toolchain.'
    }
    if ($LASTEXITCODE) { throw "Frontend command failed: $($PnpmArguments -join ' ')" }
} finally { Pop-Location }
