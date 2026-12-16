$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$data = Join-Path $env:LOCALAPPDATA 'LLMForge\data'
$configPath = Join-Path $PSScriptRoot 'config.env'
if (Test-Path $configPath) {
    $line = Get-Content $configPath | Where-Object { $_ -match '^LLMFORGE_DATA_DIR=' } | Select-Object -First 1
    if ($line) { $data = [Environment]::ExpandEnvironmentVariables(($line -replace '^LLMFORGE_DATA_DIR=', '').Trim().Trim('"')) }
}

foreach ($name in 'llmforge-frontend.pid','llmforge-backend.pid','llmforge-ai.pid','llmforge-ollama.pid') {
    $pidPath = Join-Path $data $name
    $ownerPath = $pidPath + '.json'
    if (-not (Test-Path -LiteralPath $pidPath)) { continue }

    $processId = 0
    if (-not [int]::TryParse((Get-Content -LiteralPath $pidPath -Raw), [ref]$processId)) {
        Write-Warning "Invalid LLMForge PID file: $pidPath"
        continue
    }
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if (-not $process) {
        Remove-Item -LiteralPath $pidPath,$ownerPath -Force -ErrorAction SilentlyContinue
        continue
    }

    $owned = $false
    if (Test-Path -LiteralPath $ownerPath) {
        try {
            $owner = Get-Content -LiteralPath $ownerPath -Raw | ConvertFrom-Json
            $samePid = [int]$owner.processId -eq $process.Id
            $samePath = [IO.Path]::GetFullPath($process.Path).Equals(
                [IO.Path]::GetFullPath([string]$owner.executable), [StringComparison]::OrdinalIgnoreCase)
            if ($owner.PSObject.Properties.Name -contains 'startedAtFileTimeUtc') {
                $startMatches = $process.StartTime.ToFileTimeUtc() -eq [long]$owner.startedAtFileTimeUtc
            } else {
                # Compare the ISO representation emitted by the launcher directly.
                # Parsing then converting it can shift the timestamp by the local UTC offset.
                $observedStart = $process.StartTime.ToUniversalTime().ToString('o')
                $startMatches = $observedStart.Equals([string]$owner.startedAtUtc, [StringComparison]::Ordinal)
            }
            $owned = $samePid -and $samePath -and $startMatches
        } catch { $owned = $false }
    } else {
        # Legacy installs predate the ownership record; use the full command line
        # as a conservative fallback. If Windows denies inspection, retain the PID
        # marker so a later run can retry instead of silently orphaning the service.
        try {
            $legacy = Get-CimInstance Win32_Process -Filter "ProcessId=$processId" -ErrorAction Stop
            if ($name -eq 'llmforge-backend.pid') {
                $owned = $legacy.CommandLine -like "*$root*llmforge-backend-*.jar*"
            } elseif ($name -eq 'llmforge-ollama.pid') {
                $ollamaExe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
                $owned = $legacy.ExecutablePath -eq $ollamaExe -and $legacy.CommandLine -match '\bserve\b'
            } else {
                $python = Join-Path $root 'ai-engine\.venv\Scripts\python.exe'
                $owned = $legacy.ExecutablePath -eq $python -and $legacy.CommandLine -match 'app\.main|uvicorn'
            }
        } catch {
            Write-Warning "Cannot verify PID $processId because Windows denied process inspection. Leaving it running and keeping its PID file."
            continue
        }
    }

    if ($owned) {
        Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        $deadline = (Get-Date).AddSeconds(5)
        do {
            Start-Sleep -Milliseconds 200
            $stillRunning = Get-Process -Id $processId -ErrorAction SilentlyContinue
        } while ($stillRunning -and (Get-Date) -lt $deadline)
        if ($stillRunning) { Write-Warning "LLMForge process $processId did not exit after the stop request." }
        else { Write-Host "Stopped LLMForge process $processId" }
        Remove-Item -LiteralPath $pidPath,$ownerPath -Force -ErrorAction SilentlyContinue
    } else {
        Write-Warning "PID $processId is not verified as an LLMForge process; leaving the process untouched and removing the stale marker."
        Remove-Item -LiteralPath $pidPath,$ownerPath -Force -ErrorAction SilentlyContinue
    }
}
Write-Host 'LLMForge stop request completed.'
