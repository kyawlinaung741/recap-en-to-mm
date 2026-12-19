# INSTALL_REQUIREMENTS.bat step 4: put a GTX 1070-compatible FFmpeg build into
# the tool's "ffmpeg" folder. FFmpeg 9.x requires NVENC API 13.1, while the
# official Pascal/GTX 1070 driver line provides NVENC API 13.0. Pin FFmpeg 8.0.1
# so the app can use h264_nvenc instead of failing and falling back to CPU.
param(
    [string]$Url = 'https://github.com/GyanD/codexffmpeg/releases/download/8.0.1/ffmpeg-8.0.1-essentials_build.zip',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Target = Join-Path $Root 'ffmpeg'
$ExpectedVersion = '8.0.1'
$ExpectedSha256 = 'e2aaeaa0fdbc397d4794828086424d4aaa2102cef1fb6874f6ffd29c0b88b673'

function Get-FfmpegVersion([string]$Exe) {
    if (-not (Test-Path $Exe)) { return '' }
    try {
        return (& $Exe -hide_banner -version 2>$null | Select-Object -First 1).ToString()
    } catch {
        return ''
    }
}

if (-not $Force) {
    $local = Join-Path $Target 'ffmpeg.exe'
    $localProbe = Join-Path $Target 'ffprobe.exe'
    if ((Test-Path $local) -and (Test-Path $localProbe) -and
        (Get-FfmpegVersion $local) -match [regex]::Escape($ExpectedVersion)) {
        Write-Host ('FFmpeg ' + $ExpectedVersion + ': OK (' + $Target + ')'); exit 0
    }
    $pathFfmpeg = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source
    $pathProbe = (Get-Command ffprobe -ErrorAction SilentlyContinue).Source
    if ($pathFfmpeg -and $pathProbe -and (Get-FfmpegVersion $pathFfmpeg) -match [regex]::Escape($ExpectedVersion)) {
        Write-Host ('FFmpeg ' + $ExpectedVersion + ': OK (on PATH)'); exit 0
    }
    $systemFfmpeg = 'C:\ffmpeg\bin\ffmpeg.exe'
    $systemProbe = 'C:\ffmpeg\bin\ffprobe.exe'
    if ((Test-Path $systemFfmpeg) -and (Test-Path $systemProbe) -and
        (Get-FfmpegVersion $systemFfmpeg) -match [regex]::Escape($ExpectedVersion)) {
        Write-Host ('FFmpeg ' + $ExpectedVersion + ': OK (C:\ffmpeg\bin)'); exit 0
    }
}

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'  # the PowerShell 5.1 progress bar makes downloads very slow
$Zip = Join-Path $env:TEMP ('recap_ffmpeg_' + $ExpectedVersion + '.zip')
$Unpack = Join-Path $env:TEMP ('recap_ffmpeg_' + $ExpectedVersion)
Write-Host ('Downloading GTX 1070-compatible FFmpeg ' + $ExpectedVersion + ' from ' + $Url)
Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
if ((Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $ExpectedSha256) {
    throw 'FFmpeg download SHA256 does not match the pinned 8.0.1 build.'
}
if (Test-Path $Unpack) { Remove-Item -LiteralPath $Unpack -Recurse -Force }
Expand-Archive -LiteralPath $Zip -DestinationPath $Unpack -Force
New-Item -ItemType Directory -Force -Path $Target | Out-Null
$Backup = Join-Path $Target ('backup-before-' + $ExpectedVersion)
if ((Test-Path (Join-Path $Target 'ffmpeg.exe')) -or (Test-Path (Join-Path $Target 'ffprobe.exe'))) {
    New-Item -ItemType Directory -Force -Path $Backup | Out-Null
    foreach ($name in @('ffmpeg.exe', 'ffprobe.exe')) {
        $old = Join-Path $Target $name
        if (Test-Path $old) { Move-Item -LiteralPath $old -Destination (Join-Path $Backup $name) -Force }
    }
}
foreach ($name in @('ffmpeg.exe', 'ffprobe.exe')) {
    $found = Get-ChildItem -LiteralPath $Unpack -Recurse -Filter $name | Select-Object -First 1
    if (-not $found) { throw ($name + ' is not in the downloaded zip') }
    Copy-Item -LiteralPath $found.FullName -Destination (Join-Path $Target $name) -Force
}
Remove-Item -LiteralPath $Zip -Force
Remove-Item -LiteralPath $Unpack -Recurse -Force
if ((Get-FfmpegVersion (Join-Path $Target 'ffmpeg.exe')) -notmatch [regex]::Escape($ExpectedVersion)) {
    throw ('Downloaded FFmpeg version check failed; expected ' + $ExpectedVersion + '.')
}
Write-Host ('FFmpeg ' + $ExpectedVersion + ' ready: ' + $Target)
exit 0
