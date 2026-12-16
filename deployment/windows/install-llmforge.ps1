[CmdletBinding()]
param([string]$DataDirectory)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$checker = Join-Path $PSScriptRoot 'check-environment.ps1'
$bootstrap = Join-Path $PSScriptRoot 'bootstrap-prerequisites.ps1'
& $bootstrap -RepositoryRoot $root
if ($LASTEXITCODE -ne 0) { throw 'Prerequisite setup did not complete.' }
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue
$nodePath = if ($nodeCommand) { $nodeCommand.Source } else { Join-Path $env:ProgramFiles 'nodejs\node.exe' }
$npmCommand = Get-Command npm -ErrorAction SilentlyContinue
$npmCli = Join-Path $env:ProgramFiles 'nodejs\node_modules\npm\bin\npm-cli.js'
$mavenCommand = Get-Command mvn -ErrorAction SilentlyContinue
$mavenPath = if ($mavenCommand) { $mavenCommand.Source } else { Join-Path $root '.tools\apache-maven-3.9.11\bin\mvn.cmd' }
$psqlCommand = Get-Command psql -ErrorAction SilentlyContinue
$psqlPath = if ($psqlCommand) { $psqlCommand.Source } else { Join-Path $env:ProgramFiles 'PostgreSQL\16\bin\psql.exe' }

Write-Host 'LLMForge first-time setup' -ForegroundColor Cyan
& $checker -RepositoryRoot $root
if ($LASTEXITCODE -ne 0) { throw 'Install the required tools shown above, then rerun this installer.' }

& (Join-Path $PSScriptRoot 'configure-data-dir.ps1') -Path $DataDirectory
if ($LASTEXITCODE -ne 0) { throw 'Could not configure the data directory.' }
$configFile = Join-Path $PSScriptRoot 'config.env'
$configContent = Get-Content -LiteralPath $configFile -Raw
if ($configContent -match 'LLMFORGE_INTERNAL_TOKEN=GENERATE_A_RANDOM_SECRET') {
    $bytes = [byte[]]::new(48)
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $token = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
    $configContent = $configContent.Replace('LLMFORGE_INTERNAL_TOKEN=GENERATE_A_RANDOM_SECRET', "LLMFORGE_INTERNAL_TOKEN=$token")
    [IO.File]::WriteAllText($configFile, $configContent, [Text.UTF8Encoding]::new($false))
}
$javaHome = $env:JAVA_HOME
if ([string]::IsNullOrWhiteSpace($javaHome) -or -not (Test-Path (Join-Path $javaHome 'bin\java.exe'))) {
    $javaCommand = Get-Command java -ErrorAction SilentlyContinue
    if ($javaCommand) { $javaHome = Split-Path -Parent (Split-Path -Parent $javaCommand.Source) }
}
if ([string]::IsNullOrWhiteSpace($javaHome) -or -not (Test-Path (Join-Path $javaHome 'bin\java.exe'))) {
    throw 'Could not locate JDK 21. Set JAVA_HOME to its installation folder and rerun setup.'
}
$configLines = [Collections.Generic.List[string]]::new()
Get-Content -LiteralPath $configFile | ForEach-Object { if ($_ -notmatch '^LLMFORGE_JAVA_HOME=') { $configLines.Add($_) } }
$configLines.Insert(0, "LLMFORGE_JAVA_HOME=$javaHome")
[IO.File]::WriteAllLines($configFile, $configLines, [Text.UTF8Encoding]::new($false))
$configContent = Get-Content -LiteralPath $configFile -Raw
if ($configContent -match 'LLMFORGE_DB_PASSWORD=SET_A_LOCAL_DATABASE_PASSWORD') {
    $securePassword = Read-Host 'Enter the password you set for the PostgreSQL llmforge user' -AsSecureString
    $passwordPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
    try {
        $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPtr)
        $configContent = $configContent.Replace('LLMFORGE_DB_PASSWORD=SET_A_LOCAL_DATABASE_PASSWORD', "LLMFORGE_DB_PASSWORD=$plainPassword")
        [IO.File]::WriteAllText($configFile, $configContent, [Text.UTF8Encoding]::new($false))
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPtr)
        $plainPassword = $null
        $securePassword.Dispose()
    }
}
$dbPasswordMatch = [regex]::Match((Get-Content -LiteralPath $configFile -Raw), '(?m)^LLMFORGE_DB_PASSWORD=(.*)$')
if (-not $dbPasswordMatch.Success -or [string]::IsNullOrWhiteSpace($dbPasswordMatch.Groups[1].Value)) { throw 'LLMFORGE_DB_PASSWORD is empty in config.env.' }
$dbPassword = $dbPasswordMatch.Groups[1].Value
if (-not (Test-Path -LiteralPath $psqlPath)) { throw 'PostgreSQL 16 psql.exe was not found.' }

# Create or repair the least-privilege app database automatically. The passwords travel only in
# process environment variables, never in command-line arguments or the temporary SQL file.
$previousPgPassword = $env:PGPASSWORD
$dbReady = $false
try {
    $env:PGPASSWORD = $dbPassword
    & $psqlPath -w -h 127.0.0.1 -p 5432 -U llmforge -d llmforge -c 'SELECT 1' 1>$null 2>$null
    $dbReady = $LASTEXITCODE -eq 0
} finally { $env:PGPASSWORD = $previousPgPassword }
if (-not $dbReady) {
    $adminSecure = Read-Host 'Enter the PostgreSQL administrator (postgres) password once so setup can create llmforge database/user' -AsSecureString
    $adminPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($adminSecure)
    $adminPassword = $null
    $sqlPath = Join-Path $env:TEMP ('llmforge-db-setup-' + [guid]::NewGuid().ToString('N') + '.sql')
    try {
        $adminPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($adminPtr)
        @'
\set ON_ERROR_STOP on
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'llmforge') THEN
    CREATE ROLE llmforge LOGIN;
  END IF;
END $$;
\getenv app_password LLMFORGE_INSTALL_DB_PASSWORD
ALTER ROLE llmforge WITH LOGIN PASSWORD :'app_password';
SELECT format('CREATE DATABASE llmforge OWNER llmforge')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'llmforge')
\gexec
ALTER DATABASE llmforge OWNER TO llmforge;
'@ | Set-Content -LiteralPath $sqlPath -Encoding Ascii
        $env:PGPASSWORD = $adminPassword
        $env:LLMFORGE_INSTALL_DB_PASSWORD = $dbPassword
        & $psqlPath -w -h 127.0.0.1 -p 5432 -U postgres -d postgres -f $sqlPath 1>$null 2>$null
        if ($LASTEXITCODE -ne 0) { throw 'Database setup failed. Check the PostgreSQL service and administrator password, then rerun setup.' }
    } finally {
        $env:PGPASSWORD = $previousPgPassword
        Remove-Item Env:LLMFORGE_INSTALL_DB_PASSWORD -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $sqlPath) { Remove-Item -LiteralPath $sqlPath -Force }
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($adminPtr)
        $adminPassword = $null
        $adminSecure.Dispose()
    }
}

$engine = Join-Path $root 'ai-engine'
$venv = Join-Path $engine '.venv\Scripts\python.exe'
if (-not (Test-Path $venv)) { & python -m venv (Join-Path $engine '.venv'); if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python virtual environment.' } }
& $venv -m pip install -r (Join-Path $engine 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Could not install AI engine dependencies.' }
& (Join-Path $PSScriptRoot 'prepare-llmforge-tools.ps1')

$frontend = Join-Path $root 'frontend'
Push-Location $frontend
try {
    if ((Test-Path -LiteralPath $nodePath) -and (Test-Path -LiteralPath $npmCli)) { & $nodePath $npmCli ci }
    elseif ($npmCommand) { & $npmCommand.Source ci }
    else { throw 'npm is required to build the frontend.' }
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    if ((Test-Path -LiteralPath $nodePath) -and (Test-Path -LiteralPath $npmCli)) { & $nodePath $npmCli run build }
    else { & $npmCommand.Source run build }
    if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
} finally { Pop-Location }

$static = Join-Path $root 'backend\src\main\resources\static'
Copy-Item -Path (Join-Path $frontend 'dist\*') -Destination $static -Recurse -Force

if (-not (Test-Path -LiteralPath $mavenPath)) { throw 'Maven is required to build from source. Install it and rerun the installer.' }
Push-Location (Join-Path $root 'backend')
try { & $mavenPath -B verify; if ($LASTEXITCODE -ne 0) { throw 'Backend build or tests failed.' } }
finally { Pop-Location }

& (Join-Path $PSScriptRoot 'create-desktop-shortcut.ps1')
Write-Host 'Setup completed. PostgreSQL is configured. Add llama.cpp in deployment/windows/config.env when you are ready to quantize.' -ForegroundColor Green
