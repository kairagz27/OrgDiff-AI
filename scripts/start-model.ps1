param(
    [string]$ModelPath = $env:QWEN_MODEL_PATH,
    [string]$ServerPath = $env:LLAMA_SERVER_PATH,
    [string]$CudaDir = $env:LLAMA_CUDA_DIR,
    [ValidateRange(1, 65535)][int]$Port = 8080
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent

function ConvertTo-NativeArgument([string]$Value) {
    if ($Value.IndexOf([char]0) -ge 0 -or $Value -match '[\r\n]') {
        throw 'Model arguments must not contain NUL or line breaks.'
    }
    # Start-Process joins ArgumentList into one Windows command line. Quote each
    # opaque value using the native backslash/quote rules, including legacy keys.
    if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') { return $Value }
    $escaped = [regex]::Replace($Value, '(\\*)"', '$1$1\"')
    $escaped = [regex]::Replace($escaped, '(\\+)$', '$1$1')
    return '"' + $escaped + '"'
}

if (Test-Path (Join-Path $taskRoot '.env')) {
    foreach ($line in Get-Content -Encoding UTF8 (Join-Path $taskRoot '.env')) {
        if ($line -match '^\s*(QWEN_MODEL_PATH|LLAMA_SERVER_PATH|LLAMA_CUDA_DIR|LLM_API_KEY|LLM_PROVIDER|LLM_BASE_URL|LLM_MODEL|LLM_CONTEXT_SIZE|LLM_MAX_OUTPUT_TOKENS)\s*=(.*)$') {
            $settingName = $Matches[1]
            $settingValue = $Matches[2].Trim()
            if ($settingValue.Length -ge 2 -and (($settingValue.StartsWith('"') -and $settingValue.EndsWith('"')) -or ($settingValue.StartsWith("'") -and $settingValue.EndsWith("'")))) {
                $settingValue = $settingValue.Substring(1, $settingValue.Length - 2)
            }
            # Match Settings: an explicitly supplied process environment wins.
            if (![Environment]::GetEnvironmentVariable($settingName, 'Process')) {
                [Environment]::SetEnvironmentVariable($settingName, $settingValue, 'Process')
            }
        }
    }
}

if ($env:LLM_PROVIDER -and $env:LLM_PROVIDER -cnotin @('llamacpp', 'llama_cpp')) {
    throw 'start-model.ps1 launches llama.cpp. Use the already configured inference runtime for this LLM_PROVIDER.'
}
$modelAlias = if ($env:LLM_MODEL) { $env:LLM_MODEL } else { 'orgdiff-qwen' }
$modelContext = 4096
if ($env:LLM_CONTEXT_SIZE -and (![int]::TryParse($env:LLM_CONTEXT_SIZE, [ref]$modelContext) -or $modelContext -lt 1024 -or $modelContext -gt 32768)) {
    throw 'LLM_CONTEXT_SIZE must be an integer from 1024 through 32768.'
}
$outputBudget = 1800
if ($env:LLM_MAX_OUTPUT_TOKENS -and (![int]::TryParse($env:LLM_MAX_OUTPUT_TOKENS, [ref]$outputBudget) -or $outputBudget -lt 128 -or $outputBudget -gt 8192)) {
    throw 'LLM_MAX_OUTPUT_TOKENS must be an integer from 128 through 8192.'
}
if ($modelContext - $outputBudget -lt 512) {
    throw 'LLM_CONTEXT_SIZE must reserve at least 512 tokens beyond LLM_MAX_OUTPUT_TOKENS.'
}
$modelHost = '127.0.0.1'
if ($env:LLM_BASE_URL) {
    $endpoint = $null
    if ($env:LLM_BASE_URL -match '[\s\x00-\x1f]' -or ![Uri]::TryCreate($env:LLM_BASE_URL, [UriKind]::Absolute, [ref]$endpoint) -or $endpoint.Scheme -cne 'http' -or $endpoint.UserInfo -or $endpoint.Query -or $endpoint.Fragment -or $endpoint.AbsolutePath.TrimEnd('/') -cne '/v1') {
        throw 'The llama.cpp launcher requires a loopback HTTP LLM_BASE_URL ending in /v1.'
    }
    $endpointHost = $endpoint.DnsSafeHost
    if ($endpointHost.Contains(':')) {
        # .NET Framework expands ::1 while current .NET preserves the short form.
        $endpointAddress = $null
        if (![Net.IPAddress]::TryParse($endpointHost, [ref]$endpointAddress)) {
            throw 'Invalid local inference host.'
        }
        $endpointHost = $endpointAddress.ToString()
    }
    if ($endpointHost -notin @('127.0.0.1', 'localhost', '::1')) {
        throw 'The llama.cpp launcher requires a loopback HTTP LLM_BASE_URL ending in /v1.'
    }
    if (!$PSBoundParameters.ContainsKey('Port')) {
        $Port = $endpoint.Port
    } elseif ($Port -ne $endpoint.Port) {
        Write-Warning 'The explicit -Port differs from LLM_BASE_URL. Configure the app to use the same port.'
    }
    if ($endpointHost -eq '::1') { $modelHost = '::1' }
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
$serverArguments = @('--model', $ModelPath, '--host', $modelHost, '--port', "$Port", '--alias', $modelAlias, '--ctx-size', "$modelContext", '--parallel', '1', '--gpu-layers', '99', '--threads', '8', '--jinja', '--reasoning', 'off', '--offline', '--no-agent', '--no-webui', '--no-slots', '--no-ui-mcp-proxy')
$serverArguments += @('--api-key', $env:LLM_API_KEY)
$nativeArguments = @($serverArguments | ForEach-Object { ConvertTo-NativeArgument $_ })
$process = Start-Process -FilePath $ServerPath -ArgumentList $nativeArguments -WorkingDirectory $taskRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'model.stdout.log') -RedirectStandardError (Join-Path $logDir 'model.stderr.log')
$process.Id | Set-Content (Join-Path $taskRoot '.local/model.pid')
$healthHost = if ($modelHost -eq '::1') { '[::1]' } else { $modelHost }
Write-Output "Started existing Qwen3 as process $($process.Id). Health: http://${healthHost}:$Port/health"
