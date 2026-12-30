@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run INSTALL_REQUIREMENTS.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install "openvino==2025.4.1" "openvino-genai==2025.4.0"
set "install_result=%errorlevel%"
pause
exit /b %install_result%
