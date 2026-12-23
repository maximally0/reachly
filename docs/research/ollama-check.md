# Local Ollama acceptance check

The [opt-in test](../../tests/test_ollama_live.py) registers a temporary private workspace, connects its local model, adds a fictional company with no recipient address, queues one draft through the HTTP API and executes the real worker. It calls the FastAPI application in process. The [writing adapter](../../engine/providers/writing.py) talks to the local model server over HTTP at `127.0.0.1:11434`. Reachly stores the result for human review.

The test checks the job, draft, evidence and token ledger. It requires a single completed attempt, a source excerpt that occurs in the submitted record, one short question relevant to the brief, no approval, and empty mailbox, message and campaign collections. It removes the temporary SQLite workspace when finished. The rest of the suite skips this check by default.

## Start the verified Windows model in this checkout

Use a PowerShell 7.4 or newer terminal in the repository root. The [local launcher](../../scripts/local-model.ps1) verifies the optional CPU files and model under `.cache/ollama/`, checks that port 11434 is free and runs a dedicated server with cloud features disabled. It makes no download and changes no user settings.

```powershell
.\scripts\local-model.ps1
```

Keep the terminal open. In a **private** Reachly workspace, open **Settings → Models & data → Ollama → Connect**, enter `qwen2.5:1.5b` in **Model ID** and save. The provider becomes the writing default. Generate a draft and review its content and source excerpt. Press **Enter** in the launcher terminal to stop this local server. Choose the template provider again if you want to draft while the model is offline.

For a self-contained check that starts and stops its own instance, run `.\scripts\local-model.ps1 -RunCheck` when port 11434 is free. Use `-VerifyOnly` to check file integrity without starting anything.

The verified runtime and model are local cache files. They are excluded from Git, the Docker context and desktop packages. A fresh checkout requires separate model setup. The worker needs the same loopback network as Ollama. A Docker container's loopback is private to that container unless explicitly shared.

## What ran

The acceptance run used Windows x64, Python 3.13.3 and a standalone [Ollama v0.40.25](https://github.com/ollama/ollama/releases/tag/v0.40.25) server. The server had its own temporary profile and model store under `.cache/ollama/`. It ran at below-normal priority on four logical processors, with one model, one concurrent request, 2,048 context tokens and no visible GPU devices.

| Artifact | Verification |
| --- | --- |
| Windows CPU files | Selected from the official [standalone ZIP](https://docs.ollama.com/windows) using HTTP ranges. Windows verified the Authenticode signatures of all 28 selected EXEs and DLLs as Ollama Inc. The signer certificate thumbprint was `716CD3BC8C02361431A18F56F98C72DE88066103`. |
| `ollama.exe` | The selected file had SHA-256 `78b3535503c3a79d6b8cd6eb1ae5819497b31b4ce73eac458a7c0bb1be1130ff`. |
| `llama-server.exe` | The selected file had SHA-256 `48a6e366bf5fa2012d947ca42cf7827378032b7066b34dcbf766353315597b93`. |
| [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) | Ollama’s `qwen2.5:1.5b` tag, Q4_K_M, with an Apache 2.0 license in the model manifest. The [registry manifest](https://registry.ollama.ai/v2/library/qwen2.5/manifests/1.5b) had SHA-256 `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b`. |
| Model weights | 986,048,512 bytes. SHA-256 `183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4`. Every downloaded layer and the config were checked against the manifest’s sizes and digests. |

Only the runtime and model downloads needed external access. The local server reported cloud features disabled, a loopback listener and CPU inference. No provider account, hosted inference, actual prospect or email account was used. The runtime and weights are excluded from source control.

## Recorded result

On 23 December 2026 UTC, the Windows launcher completed one opt-in check in 21.23 seconds. The separate occupied-port check refused to start a second service. After the run the test instance stopped and the loopback port was available again.

| Measurement | Observed value |
| --- | --- |
| Worker | One attempt, 100% complete, 17.21 seconds including model loading |
| [Ollama process](https://docs.ollama.com/api/ps) | 2,048 context tokens, 0 bytes of VRAM |
| Draft | 23-character subject and one 14-word question on the requested topic |
| Evidence | 38 characters copied exactly from the supplied description |
| Usage | 435 input tokens, 70 output tokens, both provider-reported |
| Provider fee | USD 0.00, excluding hardware and electricity |
| Approval and delivery | Unapproved draft, no mailboxes, no campaigns and zero messages |

The test reports counts and checks without printing generated content. Timing and wording can vary. Early runs exposed a non-verbatim citation, sender confusion and a name placeholder. The [local adapter](../../engine/providers/writing.py) now supplies explicit field instructions and up to six short, exact source choices through the output schema. Reachly independently verifies the selected excerpt before saving it. The draft and reply views show the excerpt with the model’s rationale. A matching quote cannot establish that the entire message is accurate. Review claims, tone, identity and placeholders before approval.

## Reproduce

Use the repository’s Python 3.13 environment from the project root. You can use an existing trusted loopback service with the exact model installed and cloud features disabled. Skip the setup below in that case. The test leaves an existing service running.

### Fresh isolated server on Windows

Start a separate PowerShell terminal only if port 11434 is free. A dedicated shell keeps the environment changes local to that process. Download `ollama-windows-amd64.zip` from the [official release](https://github.com/ollama/ollama/releases/tag/v0.40.25) to `.cache/ollama/`. The following full-archive setup is simpler to reproduce than the CPU-only range download. It verifies the complete archive against the [published release digest](https://api.github.com/repos/ollama/ollama/releases/tags/v0.40.25).

```powershell
$ErrorActionPreference = 'Stop'
$cache = (Resolve-Path .cache/ollama).Path
$zip = Join-Path $cache 'ollama-windows-amd64.zip'
$expected = '200af8fb0c11526e1f35fff6302edd18908e571da77d30a228eeed49a73b0ec1'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) {
    throw 'Check the release version and archive integrity.'
}
$cli = Join-Path $cache 'standalone'
Expand-Archive -LiteralPath $zip -DestinationPath $cli
$profileRoot = Join-Path $cache 'local-profile'
New-Item -ItemType Directory -Path $profileRoot -Force | Out-Null
$env:USERPROFILE = $env:HOME = $profileRoot
$env:HOMEPATH = $profileRoot.Substring(2)
$env:LOCALAPPDATA = $env:APPDATA = $profileRoot
$env:TEMP = $env:TMP = $profileRoot
$env:OLLAMA_MODELS = Join-Path $profileRoot 'models'
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_CONTEXT_LENGTH = '2048'
$env:OLLAMA_NUM_PARALLEL = $env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_VULKAN = '0'
$env:CUDA_VISIBLE_DEVICES = $env:HIP_VISIBLE_DEVICES = '-1'
$env:GOMAXPROCS = $env:OMP_NUM_THREADS = '4'
& (Join-Path $cli 'ollama.exe') serve
```

Confirm the startup log reports `127.0.0.1:11434` and `Ollama cloud disabled: true`. See the [Ollama configuration guide](https://docs.ollama.com/faq) for local-only mode. From a second terminal, [pull the public model](https://docs.ollama.com/api/pull) into this isolated server before running the test.

```powershell
Invoke-RestMethod -NoProxy -Uri 'http://127.0.0.1:11434/api/pull' -Method Post -ContentType 'application/json' -Body '{"model":"qwen2.5:1.5b","stream":false}'
```

### Run the check

```powershell
$env:REACHLY_OLLAMA_LIVE = '1'
try {
    .venv/Scripts/python -m pytest -q -s tests/test_ollama_live.py
} finally {
    Remove-Item Env:REACHLY_OLLAMA_LIVE
}
```

On macOS or Linux with a compatible local server, use `REACHLY_OLLAMA_LIVE=1 .venv/bin/python -m pytest -q -s tests/test_ollama_live.py`. The test checks [the installed digest](https://docs.ollama.com/api/tags) and requests a [structured JSON response](https://docs.ollama.com/capabilities/structured-outputs). A future tag update can require reviewing the new model and updating the digest. It never pulls a replacement automatically.

For a server started specifically for the check, stop it with Ctrl+C in its own terminal and close the shell. The project-local cache can be retained for another run.
