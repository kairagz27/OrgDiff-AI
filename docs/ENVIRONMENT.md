# Environment audit

Audit performed on **3 November 2026** before project setup. These facts describe the development machine, not minimum requirements.

| Item | Observed |
| --- | --- |
| OS | Microsoft Windows 11 Pro, 64-bit |
| CPU | AMD Ryzen 7 7735HS, 8 cores / 16 logical processors |
| RAM | Approximately 16 GB total; approximately 6 GB initially available |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU |
| VRAM | 8,188 MiB total; 7,112 MiB initially free |
| Python | Windows Store `python` alias was unusable; `py` listed Python 3.14. The project uses an isolated venv from an already bundled Python 3.12.14. |
| Node | 24.22.1 available from the existing bundled runtime |
| Git | 2.45.1.windows.1 |
| npm | Initially absent from PATH; project tooling uses pnpm through available local runtime/tooling. |
| Docker | 29.8 installed; daemon was not running. Docker is unnecessary for SQLite mode. |
| Ollama | Not installed/discoverable; therefore `ollama list` could not run. |
| LM Studio | Not found in checked standard locations; no existing configured server selected. |
| llama.cpp | Existing `llama-server.exe` build b12001 discovered alongside the installed model project. |

## Existing model

The audit found `Qwen3-8B-Q4_K_M.gguf`, **5,027,783,488 bytes**, in another existing local project. The weights were reused in place. The executable and CUDA runtime were also reused. No extra LLM or embedding model was downloaded, and no large weight file was copied into this repository.

For privacy and portability, machine-specific absolute paths are stored only in ignored `.env`. Set `QWEN_MODEL_PATH`, `LLAMA_SERVER_PATH` and `LLAMA_CUDA_DIR` to your own existing installation when reproducing the setup.

The selected server configuration uses alias `orgdiff-qwen`, one parallel slot, 4096 context tokens, GPU layers, eight CPU threads, the Qwen chat template and non-thinking structured output. It binds to loopback. The initial healthy response arrived approximately 5.5 seconds after startup; this is an observed startup check, not an inference benchmark. The final setup additionally protects the inference endpoint with a local bearer key in ignored `.env`.

## Changes made

Project-local virtual environment, dependencies, application files, SQLite data directories and scripts were created. A hidden existing inference executable was started. No global Windows, WSL, firewall, antivirus or Docker configuration was changed. The local Git repository was initially empty; the linked private GitHub repository already existed and was empty. Publication requires the user's explicit first-push approval.

See [model setup](LOCAL_MODEL_SETUP.md), [verification](VERIFICATION.md) and the measured [evaluation report](../evaluation/results/latest.md).
