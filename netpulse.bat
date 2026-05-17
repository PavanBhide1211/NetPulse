@echo off
REM ----------------------------------------------------------------------
REM  NetPulse - one-click launcher (Windows CMD / double-click)
REM
REM  Starts continuous monitoring. Press Ctrl+C in this window to stop.
REM
REM  Defaults:
REM    - Check every 60 seconds
REM    - Full download/upload speed test every 15 cycles (about every 15 min)
REM    - Logs to .\logs\netpulse_YYYY-MM-DD.csv (one file per day)
REM
REM  To tweak, edit the variables below.
REM ----------------------------------------------------------------------

setlocal

REM --- settings you can change ---
set "INTERVAL=60"
set "SPEED_EVERY=15"
set "LOG_DIR=logs"
REM -------------------------------

cd /d "%~dp0"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

REM Get today's date as YYYY-MM-DD via PowerShell.
REM (wmic was removed in modern Windows 11, so we use Get-Date instead.)
for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"`) do set "TODAY=%%I"
set "LOG_FILE=%LOG_DIR%\netpulse_%TODAY%.csv"

echo.
echo ================================================================
echo  NetPulse
echo  Interval:     %INTERVAL%s
echo  Speed test:   every %SPEED_EVERY% cycle(s)
echo  Logging to:   %LOG_FILE%
echo  Press Ctrl+C in this window to stop.
echo ================================================================
echo.

where python >nul 2>&1
if %ERRORLEVEL%==0 (
    set "PY=python"
) else (
    set "PY=py"
)

%PY% "%~dp0netpulse.py" ^
    --watch %INTERVAL% ^
    --speed-every %SPEED_EVERY% ^
    --append "%LOG_FILE%"

endlocal
