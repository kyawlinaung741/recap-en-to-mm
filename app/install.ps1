# One-click installation, called by INSTALL_REQUIREMENTS.bat (Windows PowerShell 5.1).
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $Root 'logs'
$Venv = Join-Path $Root '.venv'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
$Cache = Join-Path $env:LOCALAPPDATA 'RecapMyanmar\setup-cache'
$PythonUrl = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe'
$VCRedistUrl = 'https://aka.ms/vs/17/release/vc_redist.x64.exe'
$TranscriptStarted = $false

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    # Native programs (notably pip) can write normal progress to stderr.
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $Exe @Arguments
        $code = $LASTEXITCODE
        if ($code -ne 0) { throw ("Command failed (" + $code + "): " + $Exe + " " + ($Arguments -join ' ')) }
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Test-Python312([string]$Exe) {
    if (-not $Exe -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'SilentlyContinue'
        & $Exe -c 'import sys, tkinter; assert sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32; tkinter.Tcl()' 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
    finally { $ErrorActionPreference = $previous }
}

function Find-Python312 {
    $candidates = @()
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        $previous = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'SilentlyContinue'
            $p = & $launcher.Source -3.12 -c 'import sys; print(sys.executable)' 2>$null | Select-Object -Last 1
            if ($LASTEXITCODE -eq 0 -and $p) { $candidates += [string]$p }
        } finally { $ErrorActionPreference = $previous }
    }
    $candidates += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    $candidates += (Join-Path $env:ProgramFiles 'Python312\python.exe')
    foreach ($key in @('HKCU:\Software\Python\PythonCore\3.12\InstallPath',
                       'HKLM:\Software\Python\PythonCore\3.12\InstallPath')) {
        $item = Get-Item -LiteralPath $key -ErrorAction SilentlyContinue
        if ($item) {
            $path = $item.GetValue('ExecutablePath')
            if ($path) { $candidates += [string]$path }
        }
    }
    $command = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($command -and $command.Source -notmatch '[\\/]WindowsApps[\\/]') { $candidates += $command.Source }
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (Test-Python312 $candidate) { return $candidate }
    }
    return $null
}

function Get-SignedInstaller([string]$Uri, [string]$Name, [string]$Publisher) {
    $destination = Join-Path $Cache $Name
    if (Test-Path -LiteralPath $destination) {
        $signature = Get-AuthenticodeSignature -LiteralPath $destination
        if ($signature.Status -eq 'Valid' -and $signature.SignerCertificate.Subject -match $Publisher) {
            return $destination
        }
    }
    $partial = $destination + '.download.exe'
    Write-Host ('Downloading ' + $Name + ' from its official publisher...')
    Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $partial
    $signature = Get-AuthenticodeSignature -LiteralPath $partial
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch $Publisher) {
        throw ('Installer signature verification failed: ' + $Name + '. Download only from the official website.')
    }
    Move-Item -LiteralPath $partial -Destination $destination -Force
    return $destination
}

function Test-VCRuntime {
    $runtime = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    return ($null -ne $runtime -and $runtime.Installed -eq 1)
}

try {
    if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') {
        throw 'This setup supports Windows 10/11 on x64 (Intel/AMD), not 32-bit or ARM.'
    }
    New-Item -ItemType Directory -Force -Path $LogDir, $Cache | Out-Null
    Start-Transcript -Path (Join-Path $LogDir 'install.log') -Force | Out-Null
    $TranscriptStarted = $true
    Set-Location -LiteralPath $Root
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'

    Write-Host '[1/7] Checking Python 3.12 x64 (with Tk)...'
    if (-not (Test-Python312 $VenvPython)) {
        $basePython = Find-Python312
        if (-not $basePython) {
            $installer = Get-SignedInstaller $PythonUrl 'python-3.12.10-amd64.exe' 'Python Software Foundation'
            $p = Start-Process -FilePath $installer -ArgumentList @('/passive', 'InstallAllUsers=0', 'Include_launcher=0', 'Include_pip=1', 'Include_tcltk=1', 'Include_test=0', 'PrependPath=0') -Wait -PassThru
            if ($p.ExitCode -notin @(0, 3010)) { throw ('Python installer failed: ' + $p.ExitCode) }
            $basePython = Find-Python312
            if (-not $basePython) { throw 'Python 3.12 x64 is not ready. Install from python.org with Tcl/Tk and pip, then run setup again.' }
        }
        Write-Host ('Python: ' + $basePython)
        if (Test-Path -LiteralPath $Venv) {
            $backup = $Venv + '.backup-' + [Guid]::NewGuid().ToString('N')
            Move-Item -LiteralPath $Venv -Destination $backup
            Write-Host ('Previous invalid environment preserved at ' + $backup)
        }
        Invoke-Checked $basePython @('-m', 'venv', $Venv)
    }
    if (-not (Test-Python312 $VenvPython)) { throw 'Project Python environment is not ready.' }
    Write-Host ('App Python: ' + $VenvPython)

    Write-Host '[2/7] Checking Microsoft Visual C++ x64 runtime...'
    if (-not (Test-VCRuntime)) {
        Write-Host 'Windows may ask for administrator approval to install the Microsoft runtime.'
        $installer = Get-SignedInstaller $VCRedistUrl 'vc_redist.x64.exe' 'Microsoft Corporation'
        $p = Start-Process -FilePath $installer -ArgumentList @('/install', '/passive', '/norestart') -Wait -PassThru
        if ($p.ExitCode -notin @(0, 1638, 3010)) { throw ('Microsoft runtime installer failed: ' + $p.ExitCode) }
        if ($p.ExitCode -eq 3010) { Write-Host 'A restart may be required. If the checks fail, restart and run setup again.' -ForegroundColor Yellow }
        if (-not (Test-VCRuntime)) { throw 'Microsoft Visual C++ x64 runtime is not ready. Restart or install it from Microsoft and retry.' }
    }

    Write-Host '[3/7] Installing Python packages (existing packages are reused)...'
    Invoke-Checked $VenvPython @('-m', 'pip', 'install', '--upgrade', 'pip')
    Invoke-Checked $VenvPython @('-m', 'pip', 'install', '-r', (Join-Path $Root 'requirements.txt'))
    # Keep the service-compatible Edge TTS current on a repair/reinstall.
    Invoke-Checked $VenvPython @('-m', 'pip', 'install', '--upgrade', 'edge-tts')
    Invoke-Checked $VenvPython @('-m', 'pip', 'check')

    Write-Host '[4/7] Installing Chromium for Myanmar titles and subtitles...'
    Invoke-Checked $VenvPython @('-m', 'playwright', 'install', 'chromium')

    Write-Host '[5/7] Installing or checking the pinned FFmpeg/FFprobe for Recap and Splitter...'
    Invoke-Checked 'powershell.exe' @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'get_ffmpeg.ps1'))

    Write-Host '[6/7] Preparing settings...'
    $envFile = Join-Path $Root '.env'
    if (-not (Test-Path -LiteralPath $envFile)) {
        Copy-Item -LiteralPath (Join-Path $Root '.env.example') -Destination $envFile
        Write-Host 'Created .env from .env.example (add your own Gemini key for Recap; Splitter needs no key).'
    } else { Write-Host 'Existing .env preserved.' }
    $configPath = Join-Path $Root 'config.json'
    if (Test-Path -LiteralPath $configPath) {
        try {
            $config = Get-Content -Raw -Encoding UTF8 -LiteralPath $configPath | ConvertFrom-Json
            if ($config.python_path -or $config.ffmpeg_path -or $config.ffprobe_path) {
                Write-Host 'NOTE: config.json has explicit Python/FFmpeg paths. These are preserved and may override the tested project-local tools.' -ForegroundColor Yellow
            }
        } catch { Write-Host 'NOTE: config.json could not be read; it has been preserved.' -ForegroundColor Yellow }
    }

    Write-Host '[7/7] Testing packages, Chromium, FFmpeg/FFprobe and video encoding...'
    Invoke-Checked $VenvPython @((Join-Path $PSScriptRoot 'check_install.py'))
    Write-Host ''
    Write-Host 'SETUP OK: software is ready. Double-click RUN.bat.' -ForegroundColor Green
    Write-Host 'Splitter works without a Gemini key or Whisper model. Recap downloads its Whisper model on first use.'
    Write-Host 'NVIDIA GPU Whisper may need separate CUDA/cuDNN libraries. GPU encoding requires a compatible GPU driver.'
    exit 0
} catch {
    Write-Host ('SETUP ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host ('See ' + (Join-Path $LogDir 'install.log'))
    exit 1
} finally {
    if ($TranscriptStarted) { Stop-Transcript | Out-Null }
}
