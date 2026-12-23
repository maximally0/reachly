#requires -Version 7.4
<#
.SYNOPSIS
Run the optional, separately cached Windows CPU model for Reachly on loopback.
.DESCRIPTION
Keep this terminal open and press Enter to stop. This launcher does not install
or download software. See docs/research/ollama-check.md for the cache layout.
.PARAMETER VerifyOnly
Verify the pinned local runtime and model without opening a listener.
.PARAMETER RunCheck
Run the opt-in fictional workspace check, then stop this instance.
#>
[CmdletBinding(DefaultParameterSetName = 'Serve')]
param (
    [Parameter(ParameterSetName = 'Verify')][switch]$VerifyOnly,
    [Parameter(ParameterSetName = 'Test')][switch]$RunCheck
)

$ErrorActionPreference = 'Stop'
if (!$IsWindows -or ![Environment]::Is64BitProcess) {
    throw 'Use a 64-bit Windows PowerShell 7.4+ terminal for this optional local runtime.'
}
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$cache = Join-Path $repo '.cache\ollama'
$runtime = Join-Path $cache 'runtime'
$models = Join-Path $cache 'models'
$cli = Join-Path $runtime 'ollama.exe'
$manifest = Join-Path $models 'manifests\registry.ollama.ai\library\qwen2.5\1.5b'
$modelId = 'qwen2.5:1.5b'
$modelHash = '65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b'
$runtimeHash = 'ecda3069155588e75a762fa2d4e9a93cd40a940171600b3e3007286234c3364a'
$endpoint = '127.0.0.1:11434'
if (!(Test-Path -LiteralPath $cli -PathType Leaf) -or !(Test-Path -LiteralPath $manifest -PathType Leaf)) {
    throw 'The optional CPU model cache is absent. See docs/research/ollama-check.md for setup.'
}

# This fingerprint covers every relative path and file hash in the signed CPU subset.
$lines = [Collections.Generic.List[string]]::new()
foreach ($item in Get-ChildItem -LiteralPath $runtime -Recurse -File -Force) {
    $name = [IO.Path]::GetRelativePath($runtime, $item.FullName).Replace('\', '/')
    $hash = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $lines.Add("$name $hash")
}
$lines.Sort([StringComparer]::Ordinal)
$bytes = [Text.Encoding]::UTF8.GetBytes([string]::Join([char]10, $lines.ToArray()))
if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $runtimeHash) {
    throw 'The CPU runtime differs from the verified Ollama 0.40.25 files.'
}
if ((Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $modelHash) {
    throw 'Unexpected local model manifest.'
}
$spec = Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json
foreach ($layer in (@($spec.config) + $spec.layers)) {
    if ($layer.digest -notmatch '^sha256:[a-f0-9]{64}$') { throw 'Unexpected layer name.' }
    $file = Join-Path $models ('blobs\' + $layer.digest.Replace(':', '-'))
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $layer.digest.Substring(7)) {
        throw 'The local model files do not match the pinned manifest.'
    }
}
Write-Output "Verified Ollama 0.40.25 and $modelId."
if ($VerifyOnly) { return }

# Leave existing services alone, including a different Ollama on this port.
$probe = [Net.Sockets.Socket]::new('InterNetwork', 'Stream', 'Tcp')
try {
    $probe.ExclusiveAddressUse = $true
    $probe.Bind([Net.IPEndPoint]::new([Net.IPAddress]::Loopback, 11434))
} catch {
    throw "Cannot bind $endpoint. Check whether a local service is already running."
} finally {
    $probe.Dispose()
}

$profilePath = Join-Path $cache ('session-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $profilePath
$environment = @{
    SystemRoot = $env:SystemRoot; WINDIR = $env:WINDIR; SystemDrive = $env:SystemDrive
    USERPROFILE = $profilePath; HOME = $profilePath; HOMEDRIVE = [IO.Path]::GetPathRoot($profilePath).TrimEnd('\')
    HOMEPATH = $profilePath.Substring(2); APPDATA = $profilePath; LOCALAPPDATA = $profilePath
    TMP = $profilePath; TEMP = $profilePath; OLLAMA_TMPDIR = $profilePath
    PATH = "$runtime;$runtime\lib\ollama;$env:SystemRoot\System32"; OS = $env:OS
    OLLAMA_HOST = $endpoint; OLLAMA_MODELS = $models; OLLAMA_NO_CLOUD = '1'; OLLAMA_NOPRUNE = '1'
    OLLAMA_CONTEXT_LENGTH = '2048'; OLLAMA_KEEP_ALIVE = '75s'; OLLAMA_NUM_PARALLEL = '1'
    OLLAMA_MAX_LOADED_MODELS = '1'; OLLAMA_MAX_QUEUE = '2'; CUDA_VISIBLE_DEVICES = '-1'
    HIP_VISIBLE_DEVICES = '-1'; OLLAMA_VULKAN = '0'; GOMAXPROCS = '4'; OMP_NUM_THREADS = '4'
}
$start = [Diagnostics.ProcessStartInfo]::new()
$start.FileName = $cli
$start.WorkingDirectory = $runtime
$start.ArgumentList.Add('serve')
$start.UseShellExecute = $false
$start.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
$start.CreateNoWindow = $true
$start.Environment.Clear()
foreach ($key in $environment.Keys) { $start.Environment[$key] = $environment[$key] }
$start.RedirectStandardOutput = $true
$start.RedirectStandardError = $true
$server = $null

try {
    $server = [Diagnostics.Process]::Start($start)
    # Keep model output and runtime logs out of the console and off disk.
    $null = $server.StandardOutput.BaseStream.CopyToAsync([IO.Stream]::Null)
    $null = $server.StandardError.BaseStream.CopyToAsync([IO.Stream]::Null)
    $server.PriorityClass = [Diagnostics.ProcessPriorityClass]::BelowNormal
    $mask = $server.ProcessorAffinity.ToInt64() -band 15
    if ($mask) { $server.ProcessorAffinity = [IntPtr]$mask }
    $ready = $false
    for ($i = 0; $i -lt 40 -and !$server.HasExited; $i++) {
        try {
            $version = Invoke-RestMethod -NoProxy -TimeoutSec 2 -Uri "http://$endpoint/api/version"
            if ($version.version -eq '0.40.25') { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 250 }
    }
    if (!$ready -or $server.HasExited) { throw 'The isolated Ollama service could not start.' }
    $tags = Invoke-RestMethod -NoProxy -TimeoutSec 5 -Uri "http://$endpoint/api/tags"
    if (!($tags.models | Where-Object { $_.name -eq $modelId -and $_.digest -eq $modelHash -and !$_.remote_host })) {
        throw 'The verified local model is unavailable.'
    }
    Write-Output "Ready on $endpoint. Select Ollama and enter $modelId in Reachly."
    if ($RunCheck) {
        $prior = $env:REACHLY_OLLAMA_LIVE
        try {
            $env:REACHLY_OLLAMA_LIVE = '1'
            & (Join-Path $repo '.venv\Scripts\python.exe') -m pytest -q -s --tb=short (Join-Path $repo 'tests\test_ollama_live.py')
            if ($LASTEXITCODE -ne 0) { throw 'The isolated Reachly check failed.' }
        } finally {
            $env:REACHLY_OLLAMA_LIVE = $prior
        }
    } else {
        Write-Output 'Cloud features are disabled. Keep this terminal open.'
        $null = Read-Host -Prompt 'Press Enter to stop the local model'
        if ($server.HasExited -and $server.ExitCode -ne 0) { throw 'The local model service exited unexpectedly.' }
    }
} finally {
    if ($null -ne $server) {
        if (!$server.HasExited) { $server.Kill($true) }
        $server.WaitForExit()
        $server.Dispose()
    }
    # Only the keys created for this isolated profile can be removed here.
    $identity = Join-Path $profilePath '.ollama'
    if ((Get-Item -LiteralPath $profilePath -Force).LinkType -eq $null -and
        (Test-Path -LiteralPath $identity) -and (Get-Item -LiteralPath $identity -Force).LinkType -eq $null) {
        foreach ($name in 'id_ed25519','id_ed25519.pub') {
            $leaf = Join-Path $identity $name
            if (Test-Path -LiteralPath $leaf -PathType Leaf) { Remove-Item -LiteralPath $leaf -Force }
        }
        if (!(Get-ChildItem -LiteralPath $identity -Force)) { [IO.Directory]::Delete($identity) }
    }
    if (!(Get-ChildItem -LiteralPath $profilePath -Force)) { [IO.Directory]::Delete($profilePath) }
}
