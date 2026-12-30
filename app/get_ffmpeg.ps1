# Install a verified, matching FFmpeg/FFprobe pair next to RUN.bat for both Recap and Splitter.
# FFmpeg 8.0.1 is pinned for the existing GTX 1070/NVENC API 13.0 compatibility baseline.
param(
    [string]$Url = 'https://github.com/GyanD/codexffmpeg/releases/download/8.0.1/ffmpeg-8.0.1-essentials_build.zip',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Target = Join-Path $Root 'ffmpeg'
$ExpectedVersion = '8.0.1'
$ExpectedSha256 = 'e2aaeaa0fdbc397d4794828086424d4aaa2102cef1fb6874f6ffd29c0b88b673'
$VersionPattern = '^ff(?:mpeg|probe) version ' + [regex]::Escape($ExpectedVersion) + '(?:[\s-]|$)'

function Test-FfmpegVersion([string]$Exe) {
    if (-not $Exe -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'SilentlyContinue'
        $lines = @(& $Exe -hide_banner -version 2>$null)
        return ($LASTEXITCODE -eq 0 -and $lines.Count -gt 0 -and [string]$lines[0] -match $VersionPattern)
    } catch { return $false }
    finally { $ErrorActionPreference = $previous }
}

function Test-FfmpegPair([string]$Ffmpeg, [string]$Ffprobe) {
    return ((Test-FfmpegVersion $Ffmpeg) -and (Test-FfmpegVersion $Ffprobe))
}

$localFfmpeg = Join-Path $Target 'ffmpeg.exe'
$localProbe = Join-Path $Target 'ffprobe.exe'
if (-not $Force -and (Test-FfmpegPair $localFfmpeg $localProbe)) {
    Write-Host ('FFmpeg and FFprobe ' + $ExpectedVersion + ': OK (' + $Target + ')')
    exit 0
}

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$Work = Join-Path $env:TEMP ('recap_ffmpeg_' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Staging = Join-Path $Work 'staged'
New-Item -ItemType Directory -Force -Path $Staging | Out-Null
$sourceFfmpeg = $null
$sourceProbe = $null
try {
    if (-not $Force) {
        # Copy a verified compatible pair instead of downloading again. Never
        # leave an incompatible app-local binary ahead of the PATH candidate.
        $pathFfmpeg = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue
        $pathProbe = Get-Command ffprobe.exe -ErrorAction SilentlyContinue
        $pairs = @(
            @{ Ffmpeg = (Join-Path $Target 'bin\ffmpeg.exe'); Ffprobe = (Join-Path $Target 'bin\ffprobe.exe') },
            @{ Ffmpeg = 'C:\ffmpeg\bin\ffmpeg.exe'; Ffprobe = 'C:\ffmpeg\bin\ffprobe.exe' }
        )
        if ($pathFfmpeg -and $pathProbe) {
            $pairs += @{ Ffmpeg = $pathFfmpeg.Source; Ffprobe = $pathProbe.Source }
        }
        foreach ($pair in $pairs) {
            if (Test-FfmpegPair $pair.Ffmpeg $pair.Ffprobe) {
                # A shared build may need DLLs beside the original binaries;
                # only reuse a pair that also works as two standalone files.
                $trialFfmpeg = Join-Path $Staging 'ffmpeg.exe'
                $trialProbe = Join-Path $Staging 'ffprobe.exe'
                Copy-Item -LiteralPath $pair.Ffmpeg -Destination $trialFfmpeg -Force
                Copy-Item -LiteralPath $pair.Ffprobe -Destination $trialProbe -Force
                if (-not (Test-FfmpegPair $trialFfmpeg $trialProbe)) { continue }
                $sourceFfmpeg = $pair.Ffmpeg
                $sourceProbe = $pair.Ffprobe
                Write-Host ('Reusing verified FFmpeg pair: ' + $sourceFfmpeg)
                break
            }
        }
    }

    if (-not $sourceFfmpeg) {
        $Cache = Join-Path $env:LOCALAPPDATA 'RecapMyanmar\setup-cache'
        New-Item -ItemType Directory -Force -Path $Cache | Out-Null
        $Zip = Join-Path $Cache ('ffmpeg-' + $ExpectedVersion + '-essentials_build.zip')
        $cached = (Test-Path -LiteralPath $Zip) -and ((Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant() -eq $ExpectedSha256)
        if (-not $cached -or $Force) {
            $download = Join-Path $Work 'ffmpeg.zip'
            Write-Host ('Downloading pinned FFmpeg ' + $ExpectedVersion + ' (about 101 MB) from ' + $Url)
            Invoke-WebRequest -Uri $Url -OutFile $download -UseBasicParsing
            if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash.ToLowerInvariant() -ne $ExpectedSha256) {
                throw 'Downloaded FFmpeg SHA256 does not match the pinned 8.0.1 build.'
            }
            Copy-Item -LiteralPath $download -Destination $Zip -Force
        } else { Write-Host 'Reusing SHA256-verified FFmpeg archive.' }
        $Unpack = Join-Path $Work 'unpacked'
        Expand-Archive -LiteralPath $Zip -DestinationPath $Unpack -Force
        $sourceFfmpeg = (Get-ChildItem -LiteralPath $Unpack -Recurse -Filter 'ffmpeg.exe' | Select-Object -First 1).FullName
        $sourceProbe = (Get-ChildItem -LiteralPath $Unpack -Recurse -Filter 'ffprobe.exe' | Select-Object -First 1).FullName
    }
    if (-not (Test-FfmpegPair $sourceFfmpeg $sourceProbe)) {
        throw ('FFmpeg and FFprobe must both report version ' + $ExpectedVersion + '.')
    }

    $stagedFfmpeg = Join-Path $Staging 'ffmpeg.exe'
    $stagedProbe = Join-Path $Staging 'ffprobe.exe'
    Copy-Item -LiteralPath $sourceFfmpeg -Destination $stagedFfmpeg -Force
    Copy-Item -LiteralPath $sourceProbe -Destination $stagedProbe -Force
    if (-not (Test-FfmpegPair $stagedFfmpeg $stagedProbe)) { throw 'Staged FFmpeg pair could not run.' }

    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    $Backup = Join-Path $Target ('backup-before-' + $ExpectedVersion + '-' + [Guid]::NewGuid().ToString('N'))
    $names = @('ffmpeg.exe', 'ffprobe.exe')
    $hadOriginal = @{}
    foreach ($name in $names) {
        $old = Join-Path $Target $name
        $hadOriginal[$name] = Test-Path -LiteralPath $old
        if ($hadOriginal[$name]) {
            New-Item -ItemType Directory -Force -Path $Backup | Out-Null
            Copy-Item -LiteralPath $old -Destination (Join-Path $Backup $name)
        }
    }
    try {
        foreach ($name in $names) {
            Copy-Item -LiteralPath (Join-Path $Staging $name) -Destination (Join-Path $Target $name) -Force
        }
        if (-not (Test-FfmpegPair $localFfmpeg $localProbe)) { throw 'Installed FFmpeg pair failed version check.' }
    } catch {
        foreach ($name in $names) {
            $dest = Join-Path $Target $name
            if ($hadOriginal[$name]) {
                Copy-Item -LiteralPath (Join-Path $Backup $name) -Destination $dest -Force
            } elseif (Test-Path -LiteralPath $dest) {
                Remove-Item -LiteralPath $dest -Force
            }
        }
        throw
    }
    if (Test-Path -LiteralPath $Backup) { Write-Host ('Previous FFmpeg files backed up at: ' + $Backup) }
    Write-Host ('FFmpeg and FFprobe ' + $ExpectedVersion + ' ready: ' + $Target)
    exit 0
} finally {
    if (Test-Path -LiteralPath $Work) { Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue }
}
