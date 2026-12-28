$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root '.venv\Scripts\python.exe'
& $python (Join-Path $root 'local_controller.py') diagnose
Read-Host 'Pressione Enter para fechar'

