[CmdletBinding()]
param([string]$Path)
$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$configPath = Join-Path $PSScriptRoot 'config.env'
$templatePath = Join-Path $PSScriptRoot 'config.template.env'

if ([string]::IsNullOrWhiteSpace($Path)) {
    $default = Join-Path $env:LOCALAPPDATA 'LLMForge\data'
    $answer = Read-Host "Data directory (Enter for $default)"
    $Path = if ([string]::IsNullOrWhiteSpace($answer)) { $default } else { $answer }
}
$fullPath = [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"')))
New-Item -ItemType Directory -Force -Path $fullPath | Out-Null
$resolved = (Resolve-Path -LiteralPath $fullPath).Path

$driveRoot = [IO.Path]::GetPathRoot($resolved)
$drive = [IO.DriveInfo]::new($driveRoot)
if ($drive.IsReady) {
    Write-Host ("Data directory: {0} ({1:N1} GB free)" -f $resolved, ($drive.AvailableFreeSpace / 1GB))
    if ($drive.AvailableFreeSpace -lt 10GB) { Write-Warning 'Less than 10 GB is free. Large model work may need substantially more space.' }
}
foreach ($name in 'models', 'jobs', 'tmp', 'logs', 'exports', 'datasets') {
    New-Item -ItemType Directory -Force -Path (Join-Path $resolved $name) | Out-Null
}

if (-not (Test-Path -LiteralPath $configPath)) {
    if (-not (Test-Path -LiteralPath $templatePath)) { throw "Configuration template is missing: $templatePath" }
    Copy-Item -LiteralPath $templatePath -Destination $configPath
}
$lines = [Collections.Generic.List[string]]::new()
Get-Content -LiteralPath $configPath | ForEach-Object {
    if ($_ -notmatch '^\s*LLMFORGE_DATA_DIR=') { $lines.Add($_) }
}
$lines.Insert(0, "LLMFORGE_DATA_DIR=$resolved")
[IO.File]::WriteAllLines($configPath, $lines, [Text.UTF8Encoding]::new($false))
Write-Host "Saved LLMFORGE_DATA_DIR in $configPath" -ForegroundColor Green
