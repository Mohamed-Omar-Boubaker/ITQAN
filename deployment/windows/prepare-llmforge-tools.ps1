[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$configPath = Join-Path $PSScriptRoot 'config.env'
if (-not (Test-Path -LiteralPath $configPath)) { throw 'Run install-llmforge.ps1 first.' }
$config = @{}
foreach ($line in Get-Content -LiteralPath $configPath) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') { $config[$Matches[1]] = [Environment]::ExpandEnvironmentVariables($Matches[2].Trim().Trim('"')) }
}
$data = [IO.Path]::GetFullPath($config['LLMFORGE_DATA_DIR'])
New-Item -ItemType Directory -Force -Path (Join-Path $data 'tmp'),(Join-Path $data 'tools') | Out-Null
$python = Join-Path $root 'ai-engine\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'AI Python environment is missing. Run install-llmforge.ps1.' }
function Invoke-PythonExe([string]$PythonExe, [string[]]$PythonArgs) {
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $PythonExe @PythonArgs | Out-Host
        $nativeExit = $LASTEXITCODE
        return $nativeExit
    } finally { $ErrorActionPreference = $previousPreference }
}

# Install the official portable CPU tools before the API process starts. This is idempotent:
# an existing valid installation is reused without network access.
$toolDir = $config['LLMFORGE_LLAMA_CPP_DIR']
$quantizer = if ($toolDir) { Join-Path $toolDir 'llama-quantize.exe' } else { '' }
$server = if ($toolDir) { Join-Path $toolDir 'llama-server.exe' } else { '' }
if (-not (Test-Path -LiteralPath $quantizer) -or -not (Test-Path -LiteralPath $server)) {
    & (Join-Path $PSScriptRoot 'setup-llamacpp.ps1')
    foreach ($line in Get-Content -LiteralPath $configPath) {
        if ($line -match '^LLMFORGE_LLAMA_CPP_DIR=(.*)$') { $toolDir = [Environment]::ExpandEnvironmentVariables($Matches[1].Trim().Trim('"')); break }
    }
}

# The ONNX CPU quantizer uses the ONNX graph tools and ONNX Runtime CPU wheels.
# Installing these packages does not require CUDA or a discrete GPU.
$onnxExit = Invoke-PythonExe $python @('-c', 'import onnx, onnxruntime')
if ($onnxExit -ne 0) {
    $installExit = Invoke-PythonExe $python @('-m','pip','install','onnx>=1.23,<2','onnxruntime>=1.26,<2')
    if ($installExit -ne 0) { throw 'Could not prepare the ONNX CPU quantization dependencies.' }
}

# Provision the upstream HF-to-GGUF converter from the same tagged llama.cpp source as the
# installed binary. Its Python requirements are installed into the app environment once.
$convDir = Join-Path $data 'tools\llama.cpp-source'
$convertScript = Join-Path $convDir 'convert_hf_to_gguf.py'
$converterEnv = Join-Path $data 'tools\llama-converter-env'
$converterPython = Join-Path $converterEnv 'Scripts\python.exe'
$marker = Join-Path $converterEnv 'requirements-installed.txt'
$needConverter = -not (Test-Path -LiteralPath $convertScript) -or -not (Test-Path -LiteralPath $converterPython) -or -not (Test-Path -LiteralPath $marker) -or -not $config.ContainsKey('LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT') -or [string]::IsNullOrWhiteSpace($config['LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT'])
if ($needConverter) {
    if (-not (Test-Path -LiteralPath $convertScript)) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $api = Invoke-RestMethod -Uri 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=20' -Headers @{ Accept='application/vnd.github+json'; 'User-Agent'='ITQAN-Local-Setup' } -TimeoutSec 30
        $tag = if ($toolDir -match '(b\d+)$') { $Matches[1] } else { $null }
        $release = if ($tag) { $api | Where-Object tag_name -eq $tag | Select-Object -First 1 } else { $null }
        if (-not $release -and $tag) {
            try { $release = Invoke-RestMethod -Uri "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/$tag" -Headers @{ Accept='application/vnd.github+json'; 'User-Agent'='ITQAN-Local-Setup' } -TimeoutSec 30 }
            catch { $release = $null }
        }
        if (-not $release) { $release = $api | Where-Object { $_.tag_name -match '^(b\d+|v\d+\.\d+\.\d+)$' } | Select-Object -First 1 }
        if (-not $release) { throw 'Could not find the matching official llama.cpp source release for the converter.' }
        $tmp = Join-Path $data ('tmp\itqan-converter-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        try {
            $zip = Join-Path $tmp 'source.zip'
            Write-Host "Downloading llama.cpp source $($release.tag_name) for the converter…" -ForegroundColor Cyan
            $sourceUrl = "https://codeload.github.com/ggml-org/llama.cpp/zip/refs/tags/$($release.tag_name)"
            $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
            if ($curl) {
                & $curl.Source '--fail' '--location' '--connect-timeout' '20' '--max-time' '900' '--output' $zip $sourceUrl
                if ($LASTEXITCODE -ne 0) { throw 'Could not download the official llama.cpp source archive from codeload.github.com.' }
            } else {
                Invoke-WebRequest -Uri $sourceUrl -OutFile $zip -UseBasicParsing -TimeoutSec 900
            }
            Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
            $src = Get-ChildItem -LiteralPath $tmp -Directory | Where-Object Name -like 'llama.cpp-*' | Select-Object -First 1
            if (-not $src -or -not (Test-Path (Join-Path $src.FullName 'requirements\requirements-convert_hf_to_gguf.txt'))) { throw 'The official source archive does not contain converter requirements.' }
            if (Test-Path -LiteralPath $convDir) { throw "Converter directory exists but is incomplete: $convDir. Move it aside before retrying setup." }
            Move-Item -LiteralPath $src.FullName -Destination $convDir
        } finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force } }
    }
    if (-not (Test-Path -LiteralPath $converterPython)) {
        Write-Host 'Creating isolated Hugging Face converter Python environment…' -ForegroundColor Cyan
        $venvExit = Invoke-PythonExe $python @('-m','venv',$converterEnv)
        if ($venvExit -ne 0 -or -not (Test-Path -LiteralPath $converterPython)) { throw 'Could not create the converter Python environment.' }
    }
    if (-not (Test-Path -LiteralPath $marker)) {
        Write-Host 'Installing converter dependencies in its isolated Python environment…' -ForegroundColor Cyan
        $installExit = Invoke-PythonExe $converterPython @('-m','pip','install','-r',(Join-Path $convDir 'requirements\requirements-convert_hf_to_gguf.txt'))
        if ($installExit -ne 0) { throw 'Could not install the upstream Hugging Face converter dependencies.' }
        Set-Content -LiteralPath $marker -Value 'prepared' -Encoding Ascii
    }
    $lines = [Collections.Generic.List[string]]::new()
    $setScript = $false; $setPython = $false
    foreach ($line in Get-Content -LiteralPath $configPath) {
        if ($line -match '^LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT=') { $lines.Add("LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT=$convertScript"); $setScript = $true }
        elseif ($line -match '^LLMFORGE_CONVERTER_PYTHON=') { $lines.Add("LLMFORGE_CONVERTER_PYTHON=$converterPython"); $setPython = $true }
        else { $lines.Add($line) }
    }
    if (-not $setScript) { $lines.Add("LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT=$convertScript") }
    if (-not $setPython) { $lines.Add("LLMFORGE_CONVERTER_PYTHON=$converterPython") }
    [IO.File]::WriteAllLines($configPath, $lines, [Text.UTF8Encoding]::new($false))
}
Write-Host 'ITQAN CPU tools are prepared (llama.cpp, HF-to-GGUF converter, ONNX Runtime).' -ForegroundColor Green
