# ---------------------------------------------------------------------------
#  NetPulse - one-click launcher (Windows PowerShell)
#
#  Usage:
#    .\netpulse.ps1                          # uses the defaults below
#    .\netpulse.ps1 -Interval 30 -SpeedEvery 30
#
#  Press Ctrl+C in this window to stop.
# ---------------------------------------------------------------------------

[CmdletBinding()]
param(
    [int]    $Interval   = 60,
    [int]    $SpeedEvery = 15,
    [string] $LogDir     = "logs"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

$LogPath = Join-Path $ScriptDir $LogDir
if (-not (Test-Path $LogPath)) {
    New-Item -ItemType Directory -Path $LogPath | Out-Null
}

$Today   = Get-Date -Format "yyyy-MM-dd"
$LogFile = Join-Path $LogPath ("netpulse_{0}.csv" -f $Today)

$python = "python"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $python = "py"
    } else {
        Write-Error "Python not found on PATH. Install Python 3.9+ from python.org."
        exit 1
    }
}

Write-Host ""
Write-Host "================================================================"
Write-Host "  NetPulse"
Write-Host "  Interval:     ${Interval}s"
Write-Host "  Speed test:   every $SpeedEvery cycle(s)"
Write-Host "  Logging to:   $LogFile"
Write-Host "  Press Ctrl+C in this window to stop."
Write-Host "================================================================"
Write-Host ""

& $python (Join-Path $ScriptDir "netpulse.py") `
    --watch $Interval `
    --speed-every $SpeedEvery `
    --append $LogFile
