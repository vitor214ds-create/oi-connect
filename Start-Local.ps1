$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$ffmpeg = Join-Path $root 'tools\ffmpeg\bin'
if (!(Test-Path -LiteralPath $python)) { throw 'Ambiente Python ausente. Execute a instalacao antes de iniciar.' }
if (!(Test-Path -LiteralPath (Join-Path $ffmpeg 'ffmpeg.exe')) -or !(Test-Path -LiteralPath (Join-Path $ffmpeg 'ffprobe.exe'))) { throw 'FFmpeg ou FFprobe ausente.' }
$env:PATH = "$ffmpeg;$env:PATH"
$env:ZFLOW_URL = 'http://127.0.0.1:8000'
$env:ZFLOW_DATA = Join-Path $root 'data'
Set-Location -LiteralPath $root
& $python (Join-Path $root 'local_controller.py') run
exit $LASTEXITCODE

