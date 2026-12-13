$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { & "$PSScriptRoot\setup.ps1" }
$port = if ($env:WORKFLOW_PORT) { [int]$env:WORKFLOW_PORT } else { 18763 }
$url = "http://127.0.0.1:$port"
function Test-WorkflowReady {
    try {
        $client = New-Object System.Net.WebClient
        $client.Proxy = $null
        $client.Headers.Add('X-Workflow','local')
        $client.Encoding = [Text.Encoding]::UTF8
        $result = $client.DownloadString("$url/api/state") | ConvertFrom-Json
        return $null -ne $result.sites.boss
    } catch { return $false } finally { if ($client) { $client.Dispose() } }
}
if (-not (Test-WorkflowReady)) {
    $service = Start-Process -FilePath $py -ArgumentList 'server.py' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardError "$PSScriptRoot\.local\service.log" -RedirectStandardOutput "$PSScriptRoot\.local\out.log"
    for ($i=0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 350
        if ($service.HasExited) { throw 'Check .local\service.log' }
        if (Test-WorkflowReady) { break }
    }
    if (-not (Test-WorkflowReady)) { throw 'Startup timed out. Check .local\service.log' }
    $service.Id | Set-Content -LiteralPath ".local\service.pid"
}
Write-Host $url
if (-not $env:WORKFLOW_NO_OPEN) { Start-Process $url }

