@echo off
chcp 65001 >nul
title SVN Risk Guard - 卸载与清理

cd /d "%~dp0"

python -c "import system_manager; system_manager.nuclear_uninstall(clean_reports=False, clean_logs=True); print('\n🎉 [卸载完成] 所有注册表、快捷方式与后台守护进程已彻底清除！\n')"

echo.
pause
