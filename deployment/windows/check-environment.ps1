<#
.SYNOPSIS
  Read-only prerequisite and configuration check for LLMForge on Windows.
.DESCRIPTION
  Does not install packages or change machine settings. Exits non-zero when a
  required component is missing or outside the supported version range.
#>
[CmdletBinding()]
param([string]$RepositoryRoot)
$ErrorActionPreference = 'Continue'
if ([string]::IsNullOrWhiteSpace($RepositoryRoot)) {
    $RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}
$script:Failed = $false

function Write-Check([string]$Name, [bool]$Ok, [string]$Detail, [bool]$Required = $true) {
    $label = if ($Ok) { '[OK]' } elseif ($Required) { '[MISSING]' } else { '[OPTIONAL]' }
    $color = if ($Ok) { 'Green' } elseif ($Required) { 'Red' } else { 'Yellow' }
    Write-Host ("{0,-12} {1}: {2}" -f $label, $Name, $Detail) -ForegroundColor $color
    if (-not $Ok -and $Required) { $script:Failed = $true }
}

Write-Host "LLMForge prerequisite check`nRepository: $RepositoryRoot`n"
$osOk = $env:OS -eq 'Windows_NT'
Write-Check 'Windows' $osOk $(if ($osOk) { 'Windows detected' } else { 'This deployment requires Windows.' })

$javaCommand = Get-Command java -ErrorAction SilentlyContinue
$javaPath = if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
    Join-Path $env:JAVA_HOME 'bin\java.exe'
} elseif ($javaCommand) { $javaCommand.Source }
$javaVersion = ''
if ($javaPath) { $javaVersion = (& $javaPath -version 2>&1 | Select-Object -First 1).ToString() }
$javaOk = $javaVersion -match 'version "21\.'
$javacPath = if ($env:JAVA_HOME) { Join-Path $env:JAVA_HOME 'bin\javac.exe' } else { $null }
$javacOk = $javacPath -and (Test-Path -LiteralPath $javacPath)
if (-not $javacOk) { $javacOk = [bool](Get-Command javac -ErrorAction SilentlyContinue) }
$javaOk = $javaOk -and $javacOk
Write-Check 'Java' $javaOk $(if ($javaVersion -and $javacOk) { "$javaVersion (JDK compiler available)" } elseif ($javaVersion) { "$javaVersion found, but javac is missing (a full JDK is required)" } else { 'JDK 21 is required; java was not found' })

$python = Get-Command python -ErrorAction SilentlyContinue
$pythonVersion = ''
if ($python) { $pythonVersion = (& python --version 2>&1 | Out-String).Trim() }
$pyMatch = [regex]::Match($pythonVersion, 'Python\s+(\d+)\.(\d+)')
$pythonOk = $pyMatch.Success -and ([int]$pyMatch.Groups[1].Value -gt 3 -or ([int]$pyMatch.Groups[1].Value -eq 3 -and [int]$pyMatch.Groups[2].Value -ge 11))
Write-Check 'Python' $pythonOk $(if ($pythonVersion) { $pythonVersion } else { 'Python 3.11+ is required; python was not found' })

$mavenCommand = Get-Command mvn -ErrorAction SilentlyContinue
$mavenPath = if ($mavenCommand) { $mavenCommand.Source } else { Join-Path $RepositoryRoot '.tools\apache-maven-3.9.11\bin\mvn.cmd' }
$mavenOk = Test-Path -LiteralPath $mavenPath
$mavenVersion = if ($mavenOk) { (& $mavenPath -version 2>&1 | Select-Object -First 1).ToString() } else { 'Maven is required to build from source' }
Write-Check 'Maven' $mavenOk $mavenVersion
$node = Get-Command node -ErrorAction SilentlyContinue
$nodeVersion = if ($node) { (& node --version 2>&1 | Out-String).Trim() } else { '' }
Write-Check 'Node.js' ($null -ne $node) $(if ($nodeVersion) { $nodeVersion } else { 'Node.js is required to build the UI from source' })
$npm = Get-Command npm -ErrorAction SilentlyContinue
$npmCli = Join-Path $env:ProgramFiles 'nodejs\node_modules\npm\bin\npm-cli.js'
$npmWorks = $false; $npmVersion = 'npm not found'
if ($node -and (Test-Path -LiteralPath $npmCli)) { $npmVersion = (& $node.Source $npmCli --version 2>&1 | Out-String).Trim(); $npmWorks = $LASTEXITCODE -eq 0 -and $npmVersion -match '^\d+\.' }
elseif ($npm) { $npmVersion = (& $npm.Source --version 2>&1 | Out-String).Trim(); $npmWorks = $LASTEXITCODE -eq 0 -and $npmVersion -match '^\d+\.' }
Write-Check 'npm' $npmWorks $(if ($npmWorks) { $npmVersion } else { 'npm is missing or its installation is broken' })

$psql = Get-Command psql -ErrorAction SilentlyContinue
$psqlPath = if ($psql) { $psql.Source } else { Join-Path $env:ProgramFiles 'PostgreSQL\16\bin\psql.exe' }
$psqlOk = Test-Path -LiteralPath $psqlPath
$psqlVersion = if ($psqlOk) { (& $psqlPath --version 2>&1 | Out-String).Trim() } else { 'PostgreSQL 16+ client is required; verify the server is installed and configured' }
Write-Check 'PostgreSQL' $psqlOk $psqlVersion
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
Write-Check 'Ollama' ($null -ne $ollama) $(if ($ollama) { (& ollama --version 2>&1 | Out-String).Trim() } else { 'Not installed (optional)' }) $false

$config = Join-Path $RepositoryRoot 'deployment\windows\config.env'
if (Test-Path -LiteralPath $config) {
    Write-Check 'Config' $true "Found $config"
    $configText = Get-Content -LiteralPath $config -Raw
    $dataDirMatch = [regex]::Match($configText, '(?m)^LLMFORGE_DATA_DIR=(.+)$')
    if ($dataDirMatch.Success) {
        $dataDir = [Environment]::ExpandEnvironmentVariables($dataDirMatch.Groups[1].Value.Trim().Trim('"'))
        $drive = [IO.Path]::GetPathRoot($dataDir)
        if ($drive -and (Test-Path -LiteralPath $drive)) {
            $disk = Get-PSDrive -Name $drive.TrimEnd(':\') -ErrorAction SilentlyContinue
            if ($disk) {
                $diskDetail = '{0} - {1:N1} GB free (10 GB minimum check)' -f $dataDir, ($disk.Free / 1GB)
                Write-Check 'Data disk' ($disk.Free -gt 10GB) $diskDetail $false
            }
        } else { Write-Check 'Data path' $false "$dataDir drive is not available" $false }
    }
} else {
    Write-Check 'Config' $false 'Run install-llmforge.ps1 or copy config.template.env to config.env' $false
}

Write-Host ''
if ($script:Failed) {
    Write-Host 'Resolve the required items above before building or starting LLMForge.' -ForegroundColor Red
    exit 1
}
Write-Host 'Required tools are present. Optional integrations may still be unavailable.' -ForegroundColor Green
exit 0
