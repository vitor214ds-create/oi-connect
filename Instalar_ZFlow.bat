@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Z Flow Studio - Instalacao local
set "ZFROOT=%LOCALAPPDATA%\ZFlowStudio"
set "ZFAPP=%ZFROOT%\oi-connect-0c66ca111372cba4857386dd30e2f114ae0bab0c"
set "ZFTMP=%TEMP%\ZFlow-%RANDOM%-%RANDOM%"
set "ZFLOW_URL=http://127.0.0.1:8000"
set "ZFLOW_DATA=%ZFROOT%\data"
cd /d "%SystemRoot%\System32" || goto erro
echo [1/4] Conferindo Python 3.12 e FFmpeg...
call :paths
call :python
if errorlevel 1 (
  where winget.exe >nul 2>&1 || goto winget
  winget install --id Python.Python.3.12 -e --source winget --scope user --silent --accept-source-agreements --accept-package-agreements
  call :paths
  call :python || goto erro
)
call :video
if errorlevel 1 (
  where winget.exe >nul 2>&1 || goto winget
  winget install --id Gyan.FFmpeg -e --source winget --silent --accept-source-agreements --accept-package-agreements
  call :paths
  call :video || goto erro
)
echo [2/4] Preparando a versao testada do GitHub...
if exist "%ZFAPP%\Iniciar.bat" goto ambiente
mkdir "%ZFTMP%" || goto erro
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $zip=Join-Path $env:ZFTMP 'studio.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/vitor214ds-create/oi-connect/archive/0c66ca111372cba4857386dd30e2f114ae0bab0c.zip' -OutFile $zip; Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($zip,$env:ZFTMP); $app=Join-Path $env:ZFTMP (Split-Path -Leaf $env:ZFAPP); foreach($f in 'Iniciar.bat','requirements.txt','start.py','app.py','static\index.html'){if(!(Test-Path -LiteralPath (Join-Path $app $f))){throw 'ZIP incompleto'}}; New-Item -ItemType Directory -Force -Path $env:ZFROOT | Out-Null; if(Test-Path -LiteralPath $env:ZFAPP){throw 'Pasta de destino ocupada'}; Move-Item -LiteralPath $app -Destination $env:ZFAPP; Remove-Item -LiteralPath $zip" || goto erro
rmdir "%ZFTMP%"
:ambiente
echo [3/4] Preparando o ambiente privado...
cd /d "%ZFAPP%" || goto erro
if not exist ".venv\Scripts\python.exe" (
  %ZFPY% -m venv .venv || goto erro
)
echo [4/4] Iniciando o Z Flow Studio. Mantenha a janela aberta.
echo Para abrir novamente, execute este mesmo instalador.
echo Se o navegador nao abrir, acesse http://127.0.0.1:8000
echo Dados locais preservados em "%ZFLOW_DATA%"
call Iniciar.bat %*
if errorlevel 1 goto erro
exit /b 0
:paths
set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Launcher;%LOCALAPPDATA%\Microsoft\WinGet\Links;%ProgramFiles%\WinGet\Links;%PATH%"
exit /b 0
:python
set "ZFPY=py -3.12"
py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12)" >nul 2>&1 && exit /b 0
set "ZFPY=python"
python -c "import sys; assert sys.version_info[:2]==(3,12)" >nul 2>&1 && exit /b 0
exit /b 1
:video
ffmpeg -version >nul 2>&1 || exit /b 1
ffprobe -version >nul 2>&1 || exit /b 1
exit /b 0
:winget
echo Instale ou atualize o Instalador de Aplicativo na Microsoft Store para usar o WinGet.
:erro
echo Nao foi possivel iniciar. Confira a mensagem acima e tente novamente.
pause
exit /b 1
