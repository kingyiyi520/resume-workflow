$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path '.local\service.pid')) { return }
$parentId=[int](Get-Content .local\service.pid -First 1)
$parent=Get-CimInstance Win32_Process -Filter "ProcessId=$parentId"
$exe=(Resolve-Path '.venv\Scripts\python.exe').Path
if ($parent.ExecutablePath -ne $exe -or $parent.CommandLine -notmatch 'server\.py\s*$') { throw 'Service PID no longer belongs to this workspace.' }
$port=if($env:WORKFLOW_PORT){[int]$env:WORKFLOW_PORT}else{18763}
$client=New-Object System.Net.WebClient
$client.Proxy=$null
$client.Headers.Add('X-Workflow','local')
$client.Encoding=[Text.Encoding]::UTF8
try {
    $state=$client.DownloadString("http://127.0.0.1:$port/api/state") | ConvertFrom-Json
    if ($state.busy) {throw 'Stop the active task in the dashboard first.'}
} finally {$client.Dispose()}
$child=Get-CimInstance Win32_Process -Filter "ParentProcessId=$parentId" | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'server\.py\s*$' }
if ($child) { Stop-Process -Id $child.ProcessId } else { Stop-Process -Id $parentId }
Remove-Item -LiteralPath '.local\service.pid'


