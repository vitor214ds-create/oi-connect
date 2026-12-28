$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$launcher = Join-Path $root 'Start-Local.ps1'
$python = Join-Path $root '.venv\Scripts\python.exe'
$ffmpeg = Join-Path $root 'tools\ffmpeg\bin\ffmpeg.exe'
if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath $ffmpeg)) { throw 'Conclua a instalacao e os testes locais antes de ativar o inicio automatico.' }
$startup = [Environment]::GetFolderPath('Startup')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $startup 'Z Flow Studio Local.lnk'))
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$shortcut.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $launcher + '"'
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7
$shortcut.Description = 'Inicia o servidor e a fila locais do Z Flow Studio no logon'
$shortcut.Save()
Write-Output (Join-Path $startup 'Z Flow Studio Local.lnk')

