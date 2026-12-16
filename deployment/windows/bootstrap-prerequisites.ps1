[CmdletBinding()]
param([string]$RepositoryRoot)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($RepositoryRoot)) { $RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path }

function Test-Requirement([string]$Name) {
    switch ($Name) {
        'Java' { $c=Get-Command java -ErrorAction SilentlyContinue; $compiler=Get-Command javac -ErrorAction SilentlyContinue; if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) { $javaPath=Join-Path $env:JAVA_HOME 'bin\java.exe'; $javacOk=Test-Path (Join-Path $env:JAVA_HOME 'bin\javac.exe') } elseif ($c) { $javaPath=$c.Source; $javacOk=[bool]$compiler }; if ($javaPath) { $v=(& $javaPath -version 2>&1 | Select-Object -First 1) }; return [bool]($javacOk -and $v -match 'version "21\.') }
        'Python' { $c=Get-Command python -ErrorAction SilentlyContinue; if (-not $c) { return $false }; $v=(& $c.Source --version 2>&1 | Out-String); return [bool]($v -match 'Python\s+3\.(1[1-9]|[2-9][0-9])|Python\s+[4-9]\.') }
        'Node' { $c=Get-Command node -ErrorAction SilentlyContinue; if (-not $c) { return $false }; $v=(& $c.Source --version 2>&1 | Out-String).Trim().TrimStart('v'); $m=[regex]::Match($v,'^(\d+)\.(\d+)'); return $m.Success -and ([int]$m.Groups[1].Value -ge 22 -or ([int]$m.Groups[1].Value -eq 20 -and [int]$m.Groups[2].Value -ge 19)) }
        'Maven' { $c=Get-Command mvn -ErrorAction SilentlyContinue; return [bool]($c -or (Test-Path (Join-Path $RepositoryRoot '.tools\apache-maven-3.9.11\bin\mvn.cmd'))) }
        'PostgreSQL' { $c=Get-Command psql -ErrorAction SilentlyContinue; return [bool]($c -or (Test-Path (Join-Path $env:ProgramFiles 'PostgreSQL\16\bin\psql.exe'))) }
    }
}

$required = @('Java','Python','Node','Maven','PostgreSQL')
$missing = @($required | Where-Object { -not (Test-Requirement $_) })
if (-not $missing.Count) { Write-Host 'All required build tools are ready.' -ForegroundColor Green; exit 0 }
Write-Host 'First-time setup needs these standard tools:' -ForegroundColor Cyan
$missing | ForEach-Object { Write-Host "  • $_" }
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host 'Windows Package Manager (winget) is unavailable. Install App Installer from Microsoft Store, then rerun setup.' -ForegroundColor Red
    exit 1
}
$answer = Read-Host 'Download and install the missing tools now? (Y/N)'
if ($answer -notmatch '^(y|yes)$') { Write-Host 'Setup stopped before installing prerequisites.' -ForegroundColor Yellow; exit 1 }

$packages = @{
    Java       = @('EclipseAdoptium.Temurin.21.JDK', 'Temurin JDK 21')
    Python     = @('Python.Python.3.11', 'Python 3.11')
    Node       = @('OpenJS.NodeJS.LTS', 'Node.js LTS')
    Maven      = @('Apache.Maven', 'Apache Maven')
    PostgreSQL = @('PostgreSQL.PostgreSQL.16', 'PostgreSQL 16')
}
foreach ($name in $missing) {
    $id = $packages[$name][0]
    Write-Host "Installing $($packages[$name][1])…" -ForegroundColor Cyan
    $wingetArgs = @('install','--id',$id,'--exact','--accept-source-agreements','--accept-package-agreements')
    # Keep the PostgreSQL installer visible so the owner can choose the postgres
    # administrator password used by the local database; other packages are unattended.
    if ($name -ne 'PostgreSQL') { $wingetArgs += '--silent' }
    & winget @wingetArgs
    if ($LASTEXITCODE -ne 0) { throw "$($packages[$name][1]) installation failed (winget exit $LASTEXITCODE). Rerun setup after resolving the installer message." }
}

# Refresh this PowerShell process' PATH so the next setup step can see newly installed tools.
$machinePath = [Environment]::GetEnvironmentVariable('Path','Machine')
$userPath = [Environment]::GetEnvironmentVariable('Path','User')
if ($machinePath -or $userPath) { $env:Path = @($machinePath,$userPath) -join ';' }
$javaHome = [Environment]::GetEnvironmentVariable('JAVA_HOME','Machine')
if (-not $javaHome) { $javaHome = [Environment]::GetEnvironmentVariable('JAVA_HOME','User') }
if ($javaHome) { $env:JAVA_HOME = $javaHome }

$stillMissing = @($required | Where-Object { -not (Test-Requirement $_) })
if ($stillMissing.Count) {
    Write-Host "Installed packages need a fresh terminal or more setup: $($stillMissing -join ', '). Close this window, reopen setup, and continue." -ForegroundColor Yellow
    exit 1
}
Write-Host 'Required build tools are installed and ready.' -ForegroundColor Green
exit 0
