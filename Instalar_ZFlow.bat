@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Z Flow Studio - Instalacao local
set "ZFROOT=%LOCALAPPDATA%\ZFlowStudio"
set "ZFAPP=%ZFROOT%\oi-connect-f5616746ccde18f35b953ca8393bb7ab60be1916"
set "ZFTMP=%TEMP%\ZFlow-%RANDOM%-%RANDOM%"
set "ZFLOW_URL=http://127.0.0.1:8000"
set "ZFLOW_DATA=%ZFROOT%\data"
cd /d "%SystemRoot%\System32" || goto erro
powershell.exe -NoProfile -Command "$c=New-Object Net.Sockets.TcpClient;try{$c.Connect('127.0.0.1',8000)}catch{exit 0};$c.Close();try{$h=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 3 -MaximumRedirection 0; if($h.server -and $h.worker -and $h.ffmpeg){exit 10}}catch{};exit 20"
if errorlevel 20 (
  echo Porta 8000 ocupada ou servidor incompleto. Nao encerrei nenhum processo.
  goto erro
)
if errorlevel 10 (
  echo Servidor ativo. Para atualizar, encerre a versao anterior com Ctrl+C antes de reabrir.
  if /I not "%~1"=="--no-browser" start "" "http://127.0.0.1:8000"
  exit /b 0
)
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
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $zip=Join-Path $env:ZFTMP 'studio.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/vitor214ds-create/oi-connect/archive/f5616746ccde18f35b953ca8393bb7ab60be1916.zip' -OutFile $zip; Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($zip,$env:ZFTMP); $app=Join-Path $env:ZFTMP (Split-Path -Leaf $env:ZFAPP); foreach($f in 'Iniciar.bat','requirements.txt','start.py','app.py','static\index.html'){if(!(Test-Path -LiteralPath (Join-Path $app $f))){throw 'ZIP incompleto'}}; New-Item -ItemType Directory -Force -Path $env:ZFROOT | Out-Null; if(Test-Path -LiteralPath $env:ZFAPP){throw 'Pasta de destino ocupada'}; Move-Item -LiteralPath $app -Destination $env:ZFAPP; Remove-Item -LiteralPath $zip" || goto erro
rmdir "%ZFTMP%"
:ambiente
echo [3/4] Preparando o ambiente privado...
cd /d "%ZFAPP%" || goto erro
if not exist ".venv\Scripts\python.exe" (
  %ZFPY% -m venv .venv || goto erro
)
set "ZFSELF=%~f0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $dest=Join-Path $env:ZFROOT 'Abrir_ZFlow.bat'; if($env:ZFSELF -ne $dest){Copy-Item -LiteralPath $env:ZFSELF -Destination $dest -Force}; $shell=New-Object -ComObject WScript.Shell; $desktop=$shell.SpecialFolders.Item('Desktop'); if($desktop -and (Test-Path -LiteralPath $desktop)){ $link=$shell.CreateShortcut((Join-Path $desktop 'Z Flow Studio.lnk'));if(!$link.TargetPath -or $link.TargetPath -eq $dest){$link.TargetPath=$dest; $link.WorkingDirectory=$env:ZFROOT; $link.Save()} }" || echo Atalho indisponivel. Guarde o instalador.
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
