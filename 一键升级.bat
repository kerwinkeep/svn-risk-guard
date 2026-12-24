@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo === SVN Risk Guard 一键升级 ===
echo 用法：可直接把新版 .zip 拖拽到本文件图标上，或双击选择新版 .zip。
echo 本机配置、API Key、自定义规则与历史报告将完整保留，且不会产生备份碎片。
echo.

set "ZIP_ARG="
if not "%~1"=="" set "ZIP_ARG=--zip "%~1""

set "TMP_UPGRADER=%TEMP%\svn_risk_guard_upgrader_%RANDOM%.py"
copy /Y "%~dp0upgrade.py" "%TMP_UPGRADER%" >nul

python -B -X utf8 "%TMP_UPGRADER%" %ZIP_ARG% --target "%~dp0." --relaunch --self-delete
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    pause
)
exit /b %RC%
