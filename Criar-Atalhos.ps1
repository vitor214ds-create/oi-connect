$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
$controller = Join-Path $root 'local_controller.py'
$shell = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')
$startup = [Environment]::GetFolderPath('Startup')
foreach ($item in @(
    @('Abrir Z Flow Studio','open'),
    @('Reiniciar Z Flow Studio','restart'),
    @('Parar Z Flow Studio','stop'),
    @('Configurar redes sociais','configure')
)) {
    $shortcut = $shell.CreateShortcut((Join-Path $desktop ($item[0] + '.lnk')))
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = '"' + $controller + '" ' + $item[1]
    $shortcut.WorkingDirectory = $root
    $shortcut.Save()
}
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'Diagnostico Z Flow Studio.lnk'))
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$shortcut.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $root 'Diagnostico-ZFlow.ps1') + '"'
$shortcut.WorkingDirectory = $root
$shortcut.Save()
$shortcut = $shell.CreateShortcut((Join-Path $startup 'Z Flow Studio Local.lnk'))
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$shortcut.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + (Join-Path $root 'Start-Local.ps1') + '"'
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7
$shortcut.Save()
Write-Output 'Atalhos do Z Flow Studio criados.'

