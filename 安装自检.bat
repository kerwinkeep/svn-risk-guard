@echo off
call "%~dp0verify.bat" %*
exit /b %ERRORLEVEL%
