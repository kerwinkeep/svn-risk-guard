@echo off
chcp 65001 >nul
title SVN Risk Guard - Nuclear Uninstall & Cleanup

cd /d "%~dp0"

python -c "import system_manager; system_manager.nuclear_uninstall(clean_reports=False, clean_logs=True); print('\n[SUCCESS] All registry keys, shortcuts, and background services completely removed!\n')"

echo.
pause
