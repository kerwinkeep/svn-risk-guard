@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
if errorlevel 1 (
    echo [FAIL] Cannot open the SVN Risk Guard folder.
    pause
    exit /b 1
)
python -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Install Python 3.11 or later and reopen this script.
    popd
    pause
    exit /b 1
)
python -B -X utf8 "%~dp0package_release.py" %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo [FAIL] See the error above and PACKAGING.md.
popd
pause
exit /b %RESULT%
