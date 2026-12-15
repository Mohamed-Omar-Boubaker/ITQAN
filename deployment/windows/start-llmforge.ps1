[CmdletBinding()]
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$mutex = [Threading.Mutex]::new($false, 'Local\LLMForge-Service-Startup')
if (-not $mutex.WaitOne(0)) { throw 'LLMForge services are already starting.' }
try {
$configPath = Join-Path $PSScriptRoot 'config.env'
if (-not (Test-Path -LiteralPath $configPath)) { throw 'Run install-llmforge.ps1 first to create deployment/windows/config.env.' }

$config = @{}
foreach ($line in Get-Content -LiteralPath $configPath) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        $key = $Matches[1]
        $rawValue = $Matches[2].Trim()
        $config[$key] = if ($key -eq 'LLMFORGE_DB_PASSWORD') { $rawValue } else { [Environment]::ExpandEnvironmentVariables($rawValue.Trim('"')) }
    }
}
function Setting([string]$key, [string]$fallback = '') { if ($config.ContainsKey($key)) { return $config[$key] }; return $fallback }
foreach ($entry in $config.GetEnumerator()) { [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process') }
$data = Setting 'LLMFORGE_DATA_DIR'
if ([string]::IsNullOrWhiteSpace($data)) { throw 'LLMFORGE_DATA_DIR is empty. Run configure-data-dir.ps1.' }
$data = [IO.Path]::GetFullPath($data)
foreach ($name in 'models','jobs','tmp','logs','exports','datasets') { New-Item -ItemType Directory -Force -Path (Join-Path $data $name) | Out-Null }
$logs = Join-Path $data 'logs'
$aiPid = Join-Path $data 'llmforge-ai.pid'
$backendPid = Join-Path $data 'llmforge-backend.pid'
$aiHealth = 'http://127.0.0.1:' + (Setting 'LLMFORGE_PORT' '8001') + '/health'
$backendHealth = 'http://127.0.0.1:' + (Setting 'SERVER_PORT' '8080') + '/actuator/health'

function Wait-Health([string]$url, [int]$seconds, [string]$label) {
    $until = (Get-Date).AddSeconds($seconds)
    do {
        try { Invoke-RestMethod -Uri $url -TimeoutSec 2 | Out-Null; return }
        catch { Start-Sleep -Milliseconds 700 }
    } while ((Get-Date) -lt $until)
    throw "$label did not become healthy at $url. Check logs under $logs."
}
function Save-ProcessOwner([string]$pidPath, [System.Diagnostics.Process]$process, [string]$executable) {
    $record = [pscustomobject]@{
        processId = $process.Id
        executable = [IO.Path]::GetFullPath($executable)
        startedAtUtc = $process.StartTime.ToUniversalTime().ToString('o')
        startedAtFileTimeUtc = $process.StartTime.ToFileTimeUtc()
    }
    Set-Content -LiteralPath ($pidPath + '.json') -Value ($record | ConvertTo-Json -Compress) -NoNewline
}

if (Test-Path $aiPid) {
    $existing = 0
    $validPid = [int]::TryParse((Get-Content $aiPid -Raw), [ref]$existing)
    $p = if ($validPid) { Get-Process -Id $existing -ErrorAction SilentlyContinue } else { $null }
    if ($p) { Wait-Health $aiHealth 3 'AI engine' }
    else { Remove-Item -LiteralPath $aiPid,($aiPid + '.json') -Force -ErrorAction SilentlyContinue }
} else {
    $python = Join-Path $root 'ai-engine\.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) { throw 'AI engine environment is missing. Run install-llmforge.ps1.' }
    $out = Join-Path $logs 'ai-engine.stdout.log'; $err = Join-Path $logs 'ai-engine.stderr.log'
    $process = Start-Process -FilePath $python -ArgumentList @('-m','app.main') -WorkingDirectory (Join-Path $root 'ai-engine') -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    Set-Content -LiteralPath $aiPid -Value $process.Id -NoNewline
    Save-ProcessOwner $aiPid $process $python
    Wait-Health $aiHealth 60 'AI engine'
}

if (Test-Path $backendPid) {
    $existing = 0
    $validPid = [int]::TryParse((Get-Content $backendPid -Raw), [ref]$existing)
    $p = if ($validPid) { Get-Process -Id $existing -ErrorAction SilentlyContinue } else { $null }
    if ($p) { Wait-Health $backendHealth 3 'Java backend' }
    else { Remove-Item -LiteralPath $backendPid,($backendPid + '.json') -Force -ErrorAction SilentlyContinue }
} else {
    $jar = Join-Path $root 'backend\target\llmforge-backend-0.1.0.jar'
    if (-not (Test-Path $jar)) { throw 'Backend JAR is missing. Run install-llmforge.ps1.' }
    $javaHome = Setting 'LLMFORGE_JAVA_HOME' $env:JAVA_HOME
    $java = if (-not [string]::IsNullOrWhiteSpace($javaHome) -and (Test-Path (Join-Path $javaHome 'bin\java.exe'))) {
        Join-Path $javaHome 'bin\java.exe'
    } else {
        (Get-Command java -ErrorAction Stop).Source
    }
    $out = Join-Path $logs 'backend.stdout.log'; $err = Join-Path $logs 'backend.stderr.log'
    $process = Start-Process -FilePath $java -ArgumentList ('-jar', ('"' + $jar + '"')) -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    Set-Content -LiteralPath $backendPid -Value $process.Id -NoNewline
    Save-ProcessOwner $backendPid $process $java
    try { Wait-Health $backendHealth 90 'Java backend' }
    catch {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $backendPid -Force -ErrorAction SilentlyContinue
        throw
    }
}
if (-not $NoBrowser) {
    $url = 'http://127.0.0.1:' + (Setting 'SERVER_PORT' '8080')
    $edgeCandidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe')
    )
    $edge = $edgeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($edge) { Start-Process -FilePath $edge -ArgumentList @("--app=$url") }
    else { Start-Process $url }
}
Write-Host 'LLMForge is running. Use stop-llmforge.bat to stop its owned services.' -ForegroundColor Green
} catch {
    $errorLog = Join-Path $env:LOCALAPPDATA 'LLMForge\startup-error.log'
    try {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $errorLog) | Out-Null
        Add-Content -LiteralPath $errorLog -Value ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $_.Exception.Message)
        Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
        [void][System.Windows.Forms.MessageBox]::Show("LLMForge could not start. See $errorLog", 'LLMForge startup error', 'OK', 'Error')
    } catch { }
    throw
} finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
