$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Z Flow Studio Local.lnk'
if (!(Test-Path -LiteralPath $link)) { Write-Output 'Inicializacao automatica ja desativada.'; exit 0 }
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
if (!$shortcut.Arguments.Contains((Join-Path $root 'Start-Local.ps1'))) { throw 'Atalho aponta para outro local; nenhuma alteracao feita.' }
Remove-Item -LiteralPath $link
Write-Output 'Inicializacao automatica desativada. O servidor atual permanece aberto.'

