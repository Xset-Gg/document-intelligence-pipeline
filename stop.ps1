# Stops the backend and frontend started by start.ps1.
#
# Usage:  powershell -ExecutionPolicy Bypass -File .\stop.ps1

[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = "Continue"
$Root = $PSScriptRoot
$PidFile = Join-Path $Root ".run\pids.json"

function Stop-ProcessTree($procId, $label) {
    if (-not $procId) { return }
    if (Get-Process -Id $procId -ErrorAction SilentlyContinue) {
        & taskkill.exe /PID $procId /T /F | Out-Null
        Write-Host "Stopped $label (PID $procId)"
    }
}

# 1. Processes recorded by start.ps1
if (Test-Path $PidFile) {
    $state = Get-Content -Path $PidFile -Raw | ConvertFrom-Json
    Stop-ProcessTree $state.backend "backend"
    Stop-ProcessTree $state.frontend "frontend"
    Remove-Item -Path $PidFile -Force
} else {
    Write-Host "No pid file found; checking ports $BackendPort and $FrontendPort"
}

# 2. Anything still listening on our ports that is clearly this project's server
foreach ($port in @($BackendPort, $FrontendPort)) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($listener in $listeners) {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
        $commandLine = if ($info) { [string]$info.CommandLine } else { "" }
        $isOurs = $commandLine -match "uvicorn app\.main:app" -or
                  $commandLine -match "next (start|dev)" -or
                  ($commandLine -like "*$Root*")
        if ($isOurs) {
            Stop-ProcessTree $listener.OwningProcess "leftover server on port $port"
        }
    }
}

Write-Host "Done."
