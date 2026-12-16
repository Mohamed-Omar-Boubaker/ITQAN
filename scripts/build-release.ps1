[CmdletBinding()]
param([string]$OutputDirectory, [switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ([string]::IsNullOrWhiteSpace($OutputDirectory)) { $OutputDirectory = Join-Path $root 'dist-release' }
$frontend = Join-Path $root 'frontend'
$backend = Join-Path $root 'backend'
$static = Join-Path $backend 'src\main\resources\static'
$output = [IO.Path]::GetFullPath($OutputDirectory)
if ($output -eq $root -or $output.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    if ($output -notlike (Join-Path $root 'dist-release*')) { throw 'Release output must stay in dist-release under the project root.' }
}

if (-not $SkipBuild) {
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    $npmPath = if ($npm) { $npm.Source } else { $null }
    if (-not $npmPath) { throw 'Node.js and npm are required to build the frontend.' }
    $maven = Get-Command mvn.cmd -ErrorAction SilentlyContinue
    $mavenPath = if ($maven) { $maven.Source } else { Join-Path $root '.tools\apache-maven-3.9.11\bin\mvn.cmd' }
    if (-not (Test-Path $mavenPath)) { throw 'Maven is required. Install Maven or provide .tools\apache-maven-3.9.11.' }

    Push-Location $frontend
    try {
        & $npmPath ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
        & $npmPath run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
    # Vite uses content-hashed filenames. Remove only the generated assets folder
    # after resolving it beneath Spring's static root, so stale chunks cannot ship.
    $staticRoot = (Resolve-Path -LiteralPath $static).Path
    $staticAssets = Join-Path $staticRoot 'assets'
    if (Test-Path -LiteralPath $staticAssets) {
        $resolvedAssets = (Resolve-Path -LiteralPath $staticAssets).Path
        $expectedAssets = [IO.Path]::GetFullPath((Join-Path $staticRoot 'assets'))
        if (-not $resolvedAssets.Equals($expectedAssets, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Refusing to replace frontend assets outside Spring static resources.'
        }
        Remove-Item -LiteralPath $resolvedAssets -Recurse -Force
    }
    Copy-Item -Path (Join-Path $frontend 'dist\*') -Destination $static -Recurse -Force

    Push-Location $backend
    try { & $mavenPath -B clean verify; if ($LASTEXITCODE -ne 0) { throw 'Backend clean verification failed.' } }
    finally { Pop-Location }
} elseif (-not (Test-Path (Join-Path $static 'index.html'))) {
    throw 'Cannot skip the build: packaged frontend assets are missing.'
}

if (Test-Path $output) { Remove-Item -LiteralPath $output -Recurse -Force }
New-Item -ItemType Directory -Force -Path $output | Out-Null
$stage = Join-Path $output 'LLMForge-Windows'
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$copyLog = Join-Path $output 'copy.log'
& robocopy $root $stage /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP `
    /XD '.git' '.tools' 'LLMForgeData' 'node_modules' 'dist' '.npm-cache' `
        '.venv' 'venv' '__pycache__' '.pytest_cache' '.ruff_cache' 'target' 'dist-release' `
    /XF '*.gguf' '*.safetensors' '*.onnx' '*.bin' '*.pt' '*.pth' '*.log' '*.pid' '*.lock' `
        '.env' '*.local.env' 'config.env' `
    /LOG:$copyLog | Out-Null
$copyExitCode = $LASTEXITCODE
if ($copyExitCode -ge 8) { throw "Release source copy failed with robocopy exit code $copyExitCode. See $copyLog" }
# Robocopy uses exit codes 1–7 for successful copies with changes. Clear its
# native exit code so PowerShell does not report the whole packaging script as failed.
$global:LASTEXITCODE = 0

$builtJar = Join-Path $backend 'target\llmforge-backend-0.1.0.jar'
if (-not (Test-Path $builtJar)) { throw 'Built backend JAR was not found.' }
New-Item -ItemType Directory -Force -Path (Join-Path $stage 'backend\target') | Out-Null
Copy-Item -LiteralPath $builtJar -Destination (Join-Path $stage 'backend\target') -Force
$zip = Join-Path $output 'LLMForge-Windows.zip'
if (Test-Path $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Release package created: $zip" -ForegroundColor Green
Write-Host 'The ZIP contains source and a built JAR. It excludes model weights and third-party runtime binaries.'
