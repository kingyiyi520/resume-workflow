# Optional standalone tools for Windows x64. No global installer is invoked.
param([ValidateSet('BossClaw','GoodJob','GetJobs','All')][string]$Tool='All')
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
Set-Location -LiteralPath $PSScriptRoot
New-Item -Type Directory -Force -Path .local/apps | Out-Null
$apps=(Resolve-Path .local/apps).Path
function Get-VerifiedFile($Url,$File,$Hash) {
    if (-not (Test-Path -LiteralPath $File)) {
        Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile "$File.part" -TimeoutSec 600
        if ((Get-FileHash "$File.part").Hash -ne $Hash) {throw "Checksum mismatch: $File"}
        Move-Item -LiteralPath "$File.part" -Destination $File
    }
    if ((Get-FileHash $File).Hash -ne $Hash) {throw "Checksum mismatch: $File"}
}
if ($Tool -in 'All','BossClaw') {
    $file='BossClaw-2.6.4-portable.exe'
    Get-VerifiedFile "https://github.com/YanQuan-dozzy/Boss-Claw/releases/download/v2.6.4/$file" "$apps\$file" 'B3CBE05F0E21790D59F9ED03ED4E3CB4C77AEFBB347EC43DC80893C230D49327'
}
if ($Tool -in 'All','GoodJob') {
    $file='GoodJob-0.3.6-x64-setup.exe'
    Get-VerifiedFile "https://github.com/ShaneLevs/GoodJob/releases/download/v0.3.6/$file" "$apps\$file" '99A62B990AB321465FD0CD4418E65BCD684C93186221EA51A3B51F666A33EDE5'
    if (-not (Test-Path "$apps\GoodJob\GoodJob.exe")) {
        Get-VerifiedFile 'https://registry.npmjs.org/7zip-bin/-/7zip-bin-5.2.0.tgz' "$apps\7zip.tgz" '04F9738EE00BE8BE53F5D06254A9E6E4B5117B17F8B74058477D870E62764A7D'
        tar.exe -xf "$apps\7zip.tgz" -C $apps package/win/x64/7za.exe
        & "$apps\package\win\x64\7za.exe" x "$apps\$file" "-o$apps\GoodJob" -aos
        if (-not (Test-Path "$apps\GoodJob\GoodJob.exe")) { throw 'GoodJob extraction failed' }
    }
}
if ($Tool -in 'All','GetJobs') {
    # This component is distributed separately under PolyForm Noncommercial 1.0.0.
    $folder="$apps\GetJobs"
    New-Item -ItemType Directory -Force -Path "$folder\db" | Out-Null
    $release='https://github.com/loks666/get_jobs/releases/download/v2.0.1'
    Get-VerifiedFile "$release/getjobs.db.template" "$apps\getjobs.db.template" '81E837DF423F1DCF06C89F430493A244BDB17F46D7EAB6B22AFAEC94675E1C97'
    if (-not (Test-Path "$folder\db\getjobs.db")) { Copy-Item "$apps\getjobs.db.template" "$folder\db\getjobs.db" }
    if (-not (Test-Path "$folder\getjobs.jar")) {
        $source="$apps\get_jobs-src"
        $commit='634ae3826b88b654d1e83e11eaca33521b272682'
        if (-not (Test-Path "$source\.git")) { git clone --no-checkout https://github.com/loks666/get_jobs.git $source }
        if (-not (Test-Path "$source\.git")) {throw 'Get Jobs checkout failed'}
        if (-not (Test-Path "$source\gradlew.bat")) {git -C $source checkout --detach $commit}
        if ((git -C $source rev-parse HEAD) -ne $commit) {throw 'Unexpected Get Jobs revision'}
        Get-VerifiedFile "$release/dist.zip" "$apps\dist.zip" '10F41DB68E5C0CAA46F380E42D385A3EA3FB8A2B425094F3B334800DFA6B5F6E'
        tar.exe -xf "$apps\dist.zip" -C "$source\src\main\resources"
        $env:GRADLE_USER_HOME="$PSScriptRoot\.local\gradle"
        $flags=@('--no-daemon','-Dhttps.proxyHost=','-Dhttp.proxyHost=')
        $proxy=[System.Net.WebRequest]::DefaultWebProxy.GetProxy('https://repo.maven.apache.org')
        if ($proxy -and $proxy.Host -ne 'repo.maven.apache.org') {
            $flags=@('--no-daemon',"-Dhttps.proxyHost=$($proxy.Host)","-Dhttps.proxyPort=$($proxy.Port)",'-Djavax.net.ssl.trustStoreType=Windows-ROOT','-Djavax.net.ssl.trustStore=NONE')
        }
        & "$source\gradlew.bat" -p $source @flags bootJar
        if ($LASTEXITCODE -ne 0) {throw 'Get Jobs build failed. Check JDK 21 and Maven connectivity.'}
        Copy-Item "$source\build\libs\get_jobs-2.0.1.jar" "$folder\getjobs.jar"
    }
}
Write-Host 'Refresh the local dashboard.'

