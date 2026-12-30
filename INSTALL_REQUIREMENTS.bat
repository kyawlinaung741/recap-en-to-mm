@echo off
setlocal
cd /d "%~dp0"
title Install Recap English to Myanmar - Smart Sync and Splitter

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\install.ps1"
set "EXITCODE=%ERRORLEVEL%"
echo.
if not "%EXITCODE%"=="0" (
    echo SETUP FAILED - exit code %EXITCODE%.
    echo See logs\install.log and the README troubleshooting section.
) else (
    echo SETUP COMPLETE - double-click RUN.bat to start Recap or Splitter.
)
pause
exit /b %EXITCODE%
