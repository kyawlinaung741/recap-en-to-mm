@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3.12"
if "%~1"=="--reset" goto launch
%PY% -c "import cryptography, qrcode" 2>nul
if errorlevel 1 (
  %PY% -m pip install "cryptography>=42" "qrcode[pil]>=7.4" || goto end
)
where cloudflared >nul 2>nul && goto launch
if exist "%ProgramFiles%\cloudflared\cloudflared.exe" goto launch
if exist "%ProgramFiles(x86)%\cloudflared\cloudflared.exe" goto launch
choice /M "Install cloudflared using Windows Package Manager"
if errorlevel 2 goto launch
winget install --id Cloudflare.cloudflared --exact --source winget || goto help
:launch
%PY% -X utf8 mobile\auto_bridge.py %*
goto end
:help
echo Install cloudflared for Windows from https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/
goto launch
:end
pause
