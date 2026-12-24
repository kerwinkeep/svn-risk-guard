@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "%~dp0SVN Risk Guard.exe" (
    start "" "%~dp0SVN Risk Guard.exe" --ui
) else (
    start "" pythonw.exe "%~dp0control_center.py"
)
