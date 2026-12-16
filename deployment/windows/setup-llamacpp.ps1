[CmdletBinding()]
param([string]$Directory)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$configPath = Join-Path $PSScriptRoot 'config.env'
if (-not (Test-Path -LiteralPath $configPath)) { throw 'Run install-llmforge.ps1 first to create deployment/windows/config.env.' }

function Set-ConfiguredToolDirectory([string]$ToolDirectory) {
    $content = Get-Content -LiteralPath $configPath
    $updated = [Collections.Generic.List[string]]::new()
    $didUpdate = $false
    foreach ($line in $content) {
        if ($line -match '^LLMFORGE_LLAMA_CPP_DIR=') { $updated.Add("LLMFORGE_LLAMA_CPP_DIR=$ToolDirectory"); $didUpdate = $true }
        else { $updated.Add($line) }
    }
    if (-not $didUpdate) { $updated.Add("LLMFORGE_LLAMA_CPP_DIR=$ToolDirectory") }
    [IO.File]::WriteAllLines($configPath, $updated, [Text.UTF8Encoding]::new($false))
}

if ([string]::IsNullOrWhiteSpace($Directory)) {
    # Stable releases may omit binary assets. Select the newest official release entry
    # that actually publishes the Windows x64 CPU package instead of assuming /latest does.
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $releases = Invoke-RestMethod -Uri 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=20' `
        -Headers @{ Accept = 'application/vnd.github+json'; 'User-Agent' = 'LLMForge-Local-Installer' } -TimeoutSec 30
    $release = $null
    $asset = $null
    foreach ($candidate in $releases) {
        $candidateAsset = @($candidate.assets | Where-Object { $_.name -match '^llama-b[0-9]+-bin-win-cpu-x64\.zip$' } | Select-Object -First 1)
        if ($candidateAsset.Count -gt 0) { $release = $candidate; $asset = $candidateAsset[0]; break }
    }
    if (-not $release -or $release.tag_name -notmatch '^(b[0-9]+|v[0-9]+\.[0-9]+\.[0-9]+)$') {
        throw 'Could not find a tagged llama.cpp release with a Windows x64 CPU package.'
    }
    if ($asset.browser_download_url -notmatch '^https://github\.com/ggml-org/llama\.cpp/releases/download/') {
        throw 'The Windows CPU asset URL was not an official llama.cpp release URL.'
    }

    $configLines = Get-Content -LiteralPath $configPath
    $dataMatch = [regex]::Match(($configLines -join "`n"), '(?m)^LLMFORGE_DATA_DIR=(.*)$')
    $dataRoot = if ($dataMatch.Success) { [Environment]::ExpandEnvironmentVariables($dataMatch.Groups[1].Value.Trim().Trim('"')) } else { Join-Path $env:LOCALAPPDATA 'LLMForge\data' }
    $dataRoot = [IO.Path]::GetFullPath($dataRoot)
    $toolsRoot = Join-Path $dataRoot 'tools\llama.cpp'
    $installDirectory = Join-Path $toolsRoot $release.tag_name
    $existingQuantizer = Join-Path $installDirectory 'llama-quantize.exe'
    if (Test-Path -LiteralPath $existingQuantizer) {
        $toolDirectory = $installDirectory
    } else {
        $tempRoot = Join-Path $dataRoot ('tmp\llmforge-llama-' + [guid]::NewGuid().ToString('N'))
        $archivePath = Join-Path $tempRoot 'llama.cpp-windows-cpu.zip'
        $unpackPath = Join-Path $tempRoot 'unpacked'
        New-Item -ItemType Directory -Force -Path $unpackPath | Out-Null
        try {
            Write-Host ("Downloading official llama.cpp {0} Windows x64 CPU tools ({1:N1} MiB)…" -f $release.tag_name, ($asset.size / 1MB)) -ForegroundColor Cyan
            Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archivePath -UseBasicParsing -TimeoutSec 1800
            Expand-Archive -LiteralPath $archivePath -DestinationPath $unpackPath -Force
            $quantizer = Get-ChildItem -LiteralPath $unpackPath -Recurse -File | Where-Object Name -eq 'llama-quantize.exe' | Select-Object -First 1
            if (-not $quantizer) { throw 'The downloaded archive did not contain llama-quantize.exe.' }
            $sourceToolDirectory = $quantizer.Directory.FullName
            foreach ($requiredTool in 'llama-server.exe','llama-cli.exe') {
                if (-not (Test-Path -LiteralPath (Join-Path $sourceToolDirectory $requiredTool))) { throw "The CPU package is missing $requiredTool." }
            }
            New-Item -ItemType Directory -Force -Path $toolsRoot | Out-Null
            if (Test-Path -LiteralPath $installDirectory) { throw "Incomplete tool folder already exists at $installDirectory. Remove that exact folder and rerun setup." }
            Move-Item -LiteralPath $sourceToolDirectory -Destination $installDirectory
            $toolDirectory = $installDirectory
            Set-Content -LiteralPath (Join-Path $toolsRoot 'installed-release.txt') -Value ("{0}`n{1}`n" -f $release.tag_name, $asset.browser_download_url) -Encoding Ascii
        } finally {
            if (Test-Path -LiteralPath $tempRoot) { Remove-Item -LiteralPath $tempRoot -Recurse -Force }
        }
    }
} else {
    $resolved = (Resolve-Path -LiteralPath $Directory).Path
    $quantizer = Get-ChildItem -LiteralPath $resolved -Recurse -File | Where-Object Name -in @('llama-quantize.exe','llama-quantize') | Select-Object -First 1
    if (-not $quantizer) { throw 'Could not find llama-quantize in that folder.' }
    $toolDirectory = $quantizer.Directory.FullName
}

if (-not (Test-Path -LiteralPath (Join-Path $toolDirectory 'llama-server.exe'))) { throw 'llama-server.exe is missing; evaluation cannot run without it.' }
Set-ConfiguredToolDirectory $toolDirectory
Write-Host "Configured llama.cpp tools at $toolDirectory" -ForegroundColor Green
Write-Host 'Close and reopen LLMForge to load the new tools. The installed CPU build supports a simple, portable first run.' -ForegroundColor Yellow
