@echo off
setlocal
cd /d "%~dp0"
echo OPTIONAL: CPU Demucs vocal separation uses a separate environment.
echo This downloads several packages; the Demucs model downloads on first use.
echo Existing Recap dependencies and Ollama models are not changed.
if not exist ".venv\Scripts\python.exe" (
    echo Run INSTALL_REQUIREMENTS.bat first.
    pause
    exit /b 1
)
choice /C YN /M "Install optional vocal separation"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" -m venv ".venv-demucs" || goto :fail
".venv-demucs\Scripts\python.exe" -m pip install --upgrade pip || goto :fail
".venv-demucs\Scripts\python.exe" -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu || goto :fail
".venv-demucs\Scripts\python.exe" -m pip install "numpy<2" demucs==4.0.1 soundfile==0.13.1 || goto :fail
".venv-demucs\Scripts\python.exe" -m pip check || goto :fail
".venv-demucs\Scripts\python.exe" -c "import tempfile, pathlib, torch, torchaudio; d=tempfile.TemporaryDirectory(); p=pathlib.Path(d.name)/'test.wav'; torchaudio.save(str(p),torch.zeros(1,1600),16000); assert p.stat().st_size > 44; d.cleanup()" || goto :fail
echo Optional Demucs installed. Select Separate vocals in Song Translator.
pause
exit /b 0
:fail
echo Optional installation failed. Recap and normal Song Translator are unaffected.
pause
exit /b 1
