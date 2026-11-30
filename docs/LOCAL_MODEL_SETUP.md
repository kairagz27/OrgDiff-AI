# Local Qwen3 setup

OrgDiff uses the already-installed **Qwen3-8B Q4_K_M GGUF**. Model weights are not downloaded by bootstrap, copied into the repository, uploaded to GitHub or sent to an external inference service.

## Provider configuration

Copy `.env.example` to `.env` and configure an existing local server:

```dotenv
LLM_PROVIDER=llamacpp
LLM_BASE_URL=http://127.0.0.1:8080/v1
LLM_MODEL=orgdiff-qwen
LLM_CONTEXT_SIZE=4096
LLM_TIMEOUT=180
LLM_MAX_OUTPUT_TOKENS=1800
LLM_MAX_CONCURRENCY=1
# Existing server key, or leave blank for the launcher to generate a local key:
LLM_API_KEY=
```

The OpenAI-compatible protocol here is only an HTTP schema for a **local** llama.cpp or LM Studio server. No OpenAI account or API key is used. Ollama uses `LLM_PROVIDER=ollama` with a base URL such as `http://127.0.0.1:11434` and the exact installed model tag. LM Studio uses `LLM_PROVIDER=lmstudio` and its `/v1` base URL. The health endpoint checks that `LLM_MODEL` actually appears in the server's model list.

## Reusing an existing GGUF with llama.cpp

If no inference server is already running, set these local paths in ignored `.env`:

```dotenv
QWEN_MODEL_PATH=C:/path/to/existing/Qwen3-8B-Q4_K_M.gguf
LLAMA_SERVER_PATH=C:/path/to/existing/llama-server.exe
LLAMA_CUDA_DIR=C:/path/to/existing/cuda/dlls
```

Then run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-model.ps1
Invoke-RestMethod http://127.0.0.1:8080/health
```

The script launches a hidden helper process, writes its PID and logs to ignored `.local`, binds to loopback, and reuses the existing weights. It reads `.env` as UTF-8, so existing paths with non-ASCII characters work in Windows PowerShell. Explicit process environment variables take precedence over `.env`, matching the application's configuration. The launcher preserves argument boundaries for paths, aliases and existing bearer keys containing spaces, quotes or backslashes; it does not print the key.

The server alias and context follow `LLM_MODEL` and `LLM_CONTEXT_SIZE`; the defaults remain `orgdiff-qwen` and 4096 tokens. The port follows the loopback `/v1` address in `LLM_BASE_URL`. An explicit `-Port` remains available and takes precedence, with a warning when it differs from the application's configured address. Set the application to the same address before testing model availability. IPv6 loopback uses an IPv6 bind. One inference slot remains the resource-conscious default. Context must stay between 1024 and 32768 tokens and reserve at least 512 tokens beyond `LLM_MAX_OUTPUT_TOKENS`; larger valid settings can still require more VRAM than is available.

Use this launcher with `LLM_PROVIDER=llamacpp` or `llama_cpp`. If Ollama or LM Studio is selected, use that existing runtime instead; the helper rejects a different provider before loading another model. It changes only its process environment and its ignored local key/log/PID files. It does not modify Windows, WSL, firewall or global PATH settings. If the desired port already has a listener, it leaves that process alone.

On the audited machine, the final local server uses a bearer key. `get_provider(Settings())` reads `LLM_API_KEY` from ignored `.env`. Do not hardcode that key in scripts, screenshots or reports. Health checks through the application include the configured authorization.

Use the existing `llama-server --help` output as the authority for binary-specific flags. A different llama.cpp build may need a flag adjustment. Keep the Qwen chat template enabled and disable thinking for structured extraction. The default script uses `--jinja`, reasoning off, and `enable_thinking=false`; the client also supplies `/no_think` and non-thinking template settings. Structured JSON is validated independently of this configuration.

## Smoke checks

1. Start the app and open **Settings**. Confirm both server and configured model availability.
2. Upload `demo/qwen_smoke.docx` into one side of a fresh project and request extraction. This uses real local inference.
3. Check the extracted department, position, responsibility and exact source quote. Empty extraction, unsupported references, timeout and invalid JSON must be visible failures or warnings.
4. For a complete unstructured demonstration, upload `sever_before.docx` and `sever_after.docx`. This can take many requests on an 8 GB GPU.

Structured JSON/CSV demo imports do not exercise Qwen extraction. A successful structured import is not a successful model smoke test. See [verification](VERIFICATION.md) and the generated evaluation report for what actually ran.

Reproducible direct checks using the same production provider and parsers:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/smoke_local_model.py
.\.venv\Scripts\python.exe -X utf8 scripts/smoke_local_model.py --full
```

New runs write to ignored `.local/qwen-smoke.json` or `.local/docx-extraction.json` by default. Use `--output` when a separate destination is required. The public artifacts in `docs/evidence/qwen-smoke.json` and `docs/evidence/docx-extraction.json` are historical measured results with synthetic documents; routine verification does not overwrite them. The full Word extraction retains heading context and still reports unsupported facts honestly.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Server unavailable | Check its process, loopback port and `.local/logs/model.stderr.log`. |
| Model missing | Compare `LLM_MODEL` to the server's model IDs, not just the GGUF filename. |
| Custom port or alias ignored | Use the matching `LLM_BASE_URL` and `LLM_MODEL` in both application and launcher environments; process environment variables override `.env`. |
| Launcher rejects configuration | Check that the provider is llama.cpp, the base URL is loopback HTTP ending in `/v1`, and the context/output budget leaves 512 tokens for input. |
| CUDA DLL load error | Set `LLAMA_CUDA_DIR` to the directory containing the existing compatible CUDA runtime DLLs. |
| Context-budget failure | Reduce document chunk size or output budget; context includes instructions and schema. |
| Truncated or invalid JSON | Inspect output limits and structured-output support. Do not accept partial records as valid extraction. |
| Slow generation / memory pressure | Close unnecessary GPU applications, keep concurrency one and avoid downloading an additional model. |

Primary references: [Qwen3 documentation](https://qwen.readthedocs.io/en/latest/getting_started/quickstart.html), [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server), [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs).
