<#
  Baixa as ferramentas oficiais do Google (adb) para %LOCALAPPDATA%\Lobby\platform-tools.
  Não instala nada no sistema nem mexe no PATH: para remover, basta apagar a pasta.
#>
$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:LOCALAPPDATA 'Lobby'
$zip = Join-Path $env:TEMP 'platform-tools-windows.zip'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Invoke-WebRequest 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile $zip -UseBasicParsing
Expand-Archive $zip -DestinationPath $dest -Force
Remove-Item $zip
& (Join-Path $dest 'platform-tools\adb.exe') version
