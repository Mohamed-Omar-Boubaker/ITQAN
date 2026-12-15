[CmdletBinding(SupportsShouldProcess)]
param([switch]$RemoveData)
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ($PSCmdlet.ShouldProcess('LLMForge services', 'Stop')) { & (Join-Path $PSScriptRoot 'stop-llmforge.ps1') }
$shortcut = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'LLMForge.lnk'
if ((Test-Path -LiteralPath $shortcut) -and $PSCmdlet.ShouldProcess($shortcut, 'Remove shortcut')) { Remove-Item -LiteralPath $shortcut -Force }
if ($RemoveData) {
    $line = Get-Content (Join-Path $PSScriptRoot 'config.env') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^LLMFORGE_DATA_DIR=' } | Select-Object -First 1
    if ($line) {
        $data = [Environment]::ExpandEnvironmentVariables(($line -replace '^LLMFORGE_DATA_DIR=', '').Trim().Trim('"'))
        $default = Join-Path $env:LOCALAPPDATA 'LLMForge\data'
        $resolved = [IO.Path]::GetFullPath($data)
        if ($resolved -eq [IO.Path]::GetFullPath($root) -or $resolved.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Refusing to remove a data directory inside the project checkout.'
        }
        Write-Warning "Data removal explicitly requested for $resolved. Models and job history in this directory will be permanently deleted."
        if ($PSCmdlet.ShouldProcess($resolved, 'Permanently remove all LLMForge model data')) {
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
}
Write-Host 'LLMForge service stop and shortcut removal completed. Model data was retained unless -RemoveData was explicitly supplied.'
