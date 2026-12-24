@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "ARGS="
if /i "%~1"=="--preflight" set "ARGS=-Preflight"
if /i "%~1"=="--auto" set "ARGS=-Auto"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_env.ps1" %ARGS%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    if /i not "%~1"=="--preflight" pause
)
exit /b %RC%
