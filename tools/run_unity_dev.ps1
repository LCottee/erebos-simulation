param(
    [ValidateSet("none", "local")]
    [string]$Provider = "local",
    [string]$ModelId = "qwen2.5-1.5b-instruct-q4_k_m"
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backend = Join-Path $root "client\Assets\StreamingAssets\backend\hidden-agenda-backend.exe"
$unity = "C:\Program Files\Unity\Hub\Editor\6000.6.11f1\Editor\Unity.exe"
$models = Join-Path $root "client\Assets\StreamingAssets\backend\models"
$data = [IO.Path]::GetFullPath(
    (Join-Path $env:APPDATA "..\LocalLow\DefaultCompany\client\runs")
)
New-Item -ItemType Directory -Force -Path $data | Out-Null
$tokenBytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($tokenBytes)
$token = [BitConverter]::ToString($tokenBytes).Replace("-", "").ToLowerInvariant()
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = ([Net.IPEndPoint]$listener.LocalEndpoint).Port
$listener.Stop()
$backendProcess = $null

try {
    $env:HA_TOKEN = $token
    $env:HA_PROVIDER = $Provider
    $env:HA_LOCAL_MODEL_ID = $(if ($Provider -eq "local") { $ModelId } else { $null })
    $env:HA_HARDWARE_TIER = "min"
    $backendProcess = Start-Process $backend -ArgumentList @(
        "--port", $port,
        "--dev",
        "--data-dir", $data,
        "--models-dir", $models
    ) -PassThru

    $headers = @{
        Authorization = "Bearer $token"
        "X-HA-Protocol" = "1"
    }
    $ready = $false
    for ($attempt = 0; $attempt -lt 240; $attempt++) {
        try {
            $health = Invoke-RestMethod -Headers $headers `
                -Uri "http://127.0.0.1:$port/v1/health"
            if (
                $health.status -eq "ready" -and
                ($Provider -eq "none" -or $health.llama.status -eq "ready")
            ) {
                $ready = $true
                break
            }
        }
        catch {
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) {
        throw "The external backend did not become ready."
    }

    $env:HA_BACKEND_URL = "http://127.0.0.1:$port"
    $env:HA_TOKEN = $token
    $unityProcess = Start-Process $unity -ArgumentList @(
        "-projectPath", (Join-Path $root "client")
    ) -PassThru
    $unityProcess.WaitForExit()
}
finally {
    if ($backendProcess -and -not $backendProcess.HasExited) {
        try {
            Invoke-RestMethod -Method Post -Headers @{
                Authorization = "Bearer $token"
                "X-HA-Protocol" = "1"
            } -Uri "http://127.0.0.1:$port/v1/system/shutdown" | Out-Null
        }
        catch {
        }
        Start-Sleep -Seconds 2
        if (-not $backendProcess.HasExited) {
            Stop-Process -Id $backendProcess.Id -Force
        }
    }
}
