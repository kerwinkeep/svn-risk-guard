@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
python -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Install Python 3.11 or later, enable the python command, then reopen this script.
    >"%TEMP%\SVN-Risk-Guard-diagnostics.txt" echo FAIL - Install Python 3.11 or later and verify python --version.
    echo Diagnostic report: "%TEMP%\SVN-Risk-Guard-diagnostics.txt"
    pause
    exit /b 1
)
python -B -X utf8 "%~dp0diagnostics.py" %*
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
