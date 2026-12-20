@echo off
setlocal
cd /d "%~dp0.."
set "PY=python"
where py >nul 2>nul && set "PY=py -3.12"
%PY% -c "import cryptography, qrcode" 2>nul
if errorlevel 1 (
  echo First launch: installing TLS and pairing QR dependencies
  %PY% -m pip install "cryptography>=42" "qrcode[pil]>=7.4" || goto end
)
%PY% -X utf8 mobile\bridge.py
:end
pause
