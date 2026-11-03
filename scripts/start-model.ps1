param(
    [string]$ModelPath = $env:QWEN_MODEL_PATH,
    [string]$ServerPath = $env:LLAMA_SERVER_PATH,
    [string]$CudaDir = $env:LLAMA_CUDA_DIR,
    [int]$Port = 8080
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
if (Test-Path (Join-Path $taskRoot '.env')) {
    foreach ($line in Get-Content (Join-Path $taskRoot '.env')) {
        if ($line -match '^(QWEN_MODEL_PATH|LLAMA_SERVER_PATH|LLAMA_CUDA_DIR|LLM_API_KEY)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim('"'), 'Process')
        }
    }
}
if (!$ModelPath) { $ModelPath = $env:QWEN_MODEL_PATH }
if (!$ServerPath) { $ServerPath = $env:LLAMA_SERVER_PATH }
if (!$CudaDir) { $CudaDir = $env:LLAMA_CUDA_DIR }
if (!(Test-Path -LiteralPath $ModelPath -PathType Leaf)) { throw 'Set QWEN_MODEL_PATH in .env to the existing GGUF.' }
if (!(Test-Path -LiteralPath $ServerPath -PathType Leaf)) { throw 'Set LLAMA_SERVER_PATH in .env to the existing llama-server.exe.' }
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) { Write-Output "Port $Port already has a listener; inspect /health before starting another model."; return }
if (!$env:LLM_API_KEY) {
    # A project-local bearer key blocks unauthenticated browser calls to the model.
    # Keep it in ignored .env so a separate application terminal can read it.
    $keyBytes = New-Object byte[] 32
    $keyGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $keyGenerator.GetBytes($keyBytes) } finally { $keyGenerator.Dispose() }
    $env:LLM_API_KEY = [BitConverter]::ToString($keyBytes).Replace('-', '').ToLowerInvariant()
    $envPath = Join-Path $taskRoot '.env'
    $envContent = if (Test-Path $envPath) { [IO.File]::ReadAllText($envPath) } else { '' }
    if ($envContent -match '(?m)^LLM_API_KEY=.*$') {
        $envContent = [regex]::Replace($envContent, '(?m)^LLM_API_KEY=.*$', ('LLM_API_KEY=' + $env:LLM_API_KEY))
    } else {
        $envContent += "`nLLM_API_KEY=$($env:LLM_API_KEY)`n"
    }
    [IO.File]::WriteAllText($envPath, $envContent, (New-Object Text.UTF8Encoding($false)))
    Write-Output 'Generated a local model bearer key in ignored .env.'
}
$logDir = Join-Path $taskRoot '.local/logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if ($CudaDir) { $env:PATH = "$CudaDir;$env:PATH" }
$env:PATH = "$(Split-Path $ServerPath -Parent);$env:PATH"
$env:LLAMA_ARG_CHAT_TEMPLATE_KWARGS = '{"enable_thinking":false}'
$serverArguments = @('--model', ('"' + $ModelPath + '"'), '--host', '127.0.0.1', '--port', "$Port", '--alias', 'orgdiff-qwen', '--ctx-size', '4096', '--parallel', '1', '--gpu-layers', '99', '--threads', '8', '--jinja', '--reasoning', 'off', '--offline', '--no-agent', '--no-webui', '--no-slots', '--no-ui-mcp-proxy')
$serverArguments += @('--api-key', $env:LLM_API_KEY)
$process = Start-Process -FilePath $ServerPath -ArgumentList $serverArguments -WorkingDirectory $taskRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'model.stdout.log') -RedirectStandardError (Join-Path $logDir 'model.stderr.log')
$process.Id | Set-Content (Join-Path $taskRoot '.local/model.pid')
Write-Output "Started existing Qwen3 as process $($process.Id). Health: http://127.0.0.1:$Port/health"
