$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PIP_CACHE_DIR = "$PSScriptRoot\.local\pip-cache"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PSScriptRoot\.local\browsers"
New-Item -ItemType Directory -Path '.local\data' -Force | Out-Null
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        py.exe -3.12 -m venv .venv
    } else {
        python.exe -m venv .venv
    }
    if ($LASTEXITCODE -ne 0) { throw 'Use Python 3.12 to create .venv first.' }
}
& .venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe","$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object {Test-Path $_}
if (-not $edge) {
    & .venv\Scripts\python.exe -m playwright install chromium --no-shell
    if ($LASTEXITCODE -ne 0) { throw 'Chromium installation failed.' }
}
$bank = '.local\data\bank.json'
if (-not (Test-Path $bank)) {
    try {
        $src = 'https://raw.githubusercontent.com/YanQuan-dozzy/Boss-Claw/502a1167b2f6ad19ea480dfd64b7c09106f8a9d7/desktop-app/resources/bank/zh-interview-small.json'
        Invoke-WebRequest $src -UseBasicParsing -OutFile "$bank.part" -TimeoutSec 120
        if ((Get-FileHash "$bank.part").Hash -ne 'DD96FD2738B61F1BE79E3CD951AD0DF3D09AC043335CA4DCA4346303F72DD1DE') {throw 'Bank hash mismatch'}
        Move-Item -LiteralPath "$bank.part" -Destination $bank
    } catch {Write-Warning "Optional interview data unavailable. Retry setup.ps1 later. $_"}
}
Write-Host 'Ready. Run start.ps1.'

