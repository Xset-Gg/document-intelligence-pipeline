# Starts the Enterprise Document Intelligence Pipeline on Windows 11.
#   Backend  (FastAPI + SQLite)  -> http://localhost:8000   (API docs at /docs)
#   Frontend (Next.js dashboard) -> http://localhost:3000
#
# Usage:  powershell -ExecutionPolicy Bypass -File .\start.ps1
#         Add -Dev to run the Next.js dev server instead of a production build.

[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [switch]$Dev,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$RunDir = Join-Path $Root ".run"
$LogDir = Join-Path $Root "logs"
$PidFile = Join-Path $RunDir "pids.json"

function Write-Step($message) { Write-Host "==> $message" -ForegroundColor Cyan }

function Test-PortListening($port) {
    return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-ForUrl($url, $timeoutSec) {
    $deadline = (Get-Date).AddSeconds($timeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3
            if ($response.StatusCode -lt 500) { return $true }
        } catch {
            Start-Sleep -Milliseconds 800
        }
    }
    return $false
}

New-Item -ItemType Directory -Force -Path $RunDir, $LogDir, (Join-Path $Root "data") | Out-Null

# ------------------------------------------------------------------ prerequisites
Write-Step "Checking prerequisites"
if (Get-Command py -ErrorAction SilentlyContinue) {
    $bootstrap = @("py", "-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $bootstrap = @("python")
} else {
    throw "Python 3.11+ was not found. Install it from https://www.python.org/downloads/ and tick 'Add python.exe to PATH'."
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw "Node.js 20+ was not found. Install the LTS release from https://nodejs.org/."
}

foreach ($port in @($BackendPort, $FrontendPort)) {
    if (Test-PortListening $port) {
        throw "Port $port is already in use. Run .\stop.ps1 first, or choose another port."
    }
}

# ------------------------------------------------------------------ backend setup
if (-not (Test-Path $VenvPython)) {
    Write-Step "Creating Python virtual environment in backend\.venv"
    & $bootstrap[0] @($bootstrap | Select-Object -Skip 1) -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the virtual environment." }
}

$RequirementsFile = Join-Path $BackendDir "requirements.txt"
$Stamp = Join-Path $VenvDir ".requirements-installed"
$needsInstall = -not (Test-Path $Stamp) -or
    ((Get-Item $RequirementsFile).LastWriteTime -gt (Get-Item $Stamp).LastWriteTime)
if ($needsInstall) {
    Write-Step "Installing backend dependencies (first run can take a few minutes)"
    & $VenvPython -m pip install --upgrade pip --quiet
    & $VenvPython -m pip install -r $RequirementsFile --quiet
    if ($LASTEXITCODE -ne 0) { throw "pip could not install the backend requirements. See the output above." }
    New-Item -ItemType File -Force -Path $Stamp | Out-Null
}

# ------------------------------------------------------------------ frontend setup
# node_modules contains platform-specific binaries (SWC, esbuild). Anything installed on another OS
# is replaced the first time this script runs on Windows, which is detected by a marker file.
$NodeModules = Join-Path $FrontendDir "node_modules"
$NodeMarker = Join-Path $NodeModules ".docintel-windows"
$NextDir = Join-Path $FrontendDir ".next"
$forceBuild = $false
if (-not (Test-Path $NodeMarker)) {
    Write-Step "Installing frontend dependencies for Windows (first run can take a few minutes)"
    if (Test-Path $NodeModules) { Remove-Item -Recurse -Force $NodeModules }
    Push-Location $FrontendDir
    try {
        npm.cmd install --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
    } finally {
        Pop-Location
    }
    New-Item -ItemType File -Force -Path $NodeMarker | Out-Null
    $forceBuild = $true
}
if (-not $Dev -and ($forceBuild -or -not (Test-Path (Join-Path $NextDir "BUILD_ID")))) {
    Write-Step "Building the frontend for production"
    if (Test-Path $NextDir) { Remove-Item -Recurse -Force $NextDir }
    Push-Location $FrontendDir
    try {
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
    } finally {
        Pop-Location
    }
}

# ------------------------------------------------------------------ launch
Write-Step "Starting backend on http://localhost:$BackendPort"
$backend = Start-Process -FilePath $VenvPython `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
    -WorkingDirectory $BackendDir -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "backend.log") `
    -RedirectStandardError (Join-Path $LogDir "backend.err.log")

$frontendMode = if ($Dev) { "dev" } else { "start" }
Write-Step "Starting frontend on http://localhost:$FrontendPort ($frontendMode)"
$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList @("run", $frontendMode, "--", "-p", "$FrontendPort") `
    -WorkingDirectory $FrontendDir -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "frontend.log") `
    -RedirectStandardError (Join-Path $LogDir "frontend.err.log")

@{
    backend = $backend.Id
    frontend = $frontend.Id
    started = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Step "Waiting for services to become healthy"
if (-not (Wait-ForUrl "http://localhost:$BackendPort/api/health" 60)) {
    Write-Warning "Backend did not respond. Check logs\backend.err.log"
}
if (-not (Wait-ForUrl "http://localhost:$FrontendPort" 180)) {
    Write-Warning "Frontend did not respond. Check logs\frontend.err.log"
}

Write-Host ""
Write-Host "Document Intelligence Pipeline is running" -ForegroundColor Green
Write-Host "  Dashboard : http://localhost:$FrontendPort"
Write-Host "  API       : http://localhost:$BackendPort/api/health"
Write-Host "  API docs  : http://localhost:$BackendPort/docs"
Write-Host "  Stop with : .\stop.ps1"

if (-not $NoBrowser) { Start-Process "http://localhost:$FrontendPort" }
