@echo off
setlocal
cd /d "%~dp0"
where ffmpeg >nul 2>&1 || goto ffmpeg
where ffprobe >nul 2>&1 || goto ffmpeg
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto erro
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erro
if defined ZFROOT (
  ".venv\Scripts\python.exe" local_setup.py || goto erro
)
".venv\Scripts\python.exe" start.py %*
if errorlevel 1 goto erro
exit /b 0
:ffmpeg
echo Instale FFmpeg e FFprobe e adicione a pasta bin ao PATH.
pause
exit /b 1
:erro
echo Confira Python 3.12, a conexao na primeira instalacao e as mensagens acima.
pause
exit /b 1
