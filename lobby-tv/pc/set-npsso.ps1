<#
  Envia o seu NPSSO da PSN para o app Lobby na TV, sem deixar rastro no PC.

  - O código é digitado/colado num campo oculto (não aparece na tela).
  - Não fica no histórico do PowerShell, nem em arquivo, nem na área de transferência
    (o script limpa a área de transferência no final).
  - Na TV ele é guardado cifrado pelo chip de segurança (Android Keystore).
  - Só o adb consegue entregar o código ao app: outros apps da TV não conseguem.

  Uso:
    powershell -ExecutionPolicy Bypass -File .\set-npsso.ps1 -Device 10.0.0.139:PORTA
    (PORTA = a porta mostrada em "Depuração por Wi-Fi" na TV, não a de pareamento)

  Para apagar o NPSSO da TV:   .\set-npsso.ps1 -Device ... -Clear
  Para ver se está funcionando: .\set-npsso.ps1 -Device ... -Status
#>
param(
  [Parameter(Mandatory = $true)][string]$Device,
  [switch]$Clear,
  [switch]$Status
)
$ErrorActionPreference = 'Stop'

$adb = Join-Path $env:LOCALAPPDATA 'Lobby\platform-tools\adb.exe'
if (-not (Test-Path $adb)) { $adb = 'adb' }

& $adb connect $Device | Out-Null
$receiver = 'app.lobby.tv/.NpssoReceiver'

function Show-Result($out) {
  $line = ($out | Select-String 'data=') -join ''
  if ($line -match 'data="([^"]*)"') { $msg = $Matches[1] } else { $msg = ($out -join ' ') }
  if ($msg -like 'ok*') { Write-Host $msg -ForegroundColor Green } else { Write-Host $msg -ForegroundColor Yellow }
}

if ($Clear) {
  Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.CLEAR_NPSSO -f 32)
  return
}
if ($Status) {
  Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.STATUS -f 32)
  return
}

Write-Host ''
Write-Host 'Cole o NPSSO (64 caracteres) e tecle Enter. Ele não vai aparecer na tela.' -ForegroundColor Cyan
$secure = Read-Host -AsSecureString 'NPSSO'
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $npsso = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr).Trim().Trim('"')
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}

if ($npsso -notmatch '^[A-Za-z0-9]{64}$') {
  Write-Host 'Isso não parece um NPSSO (precisa ter 64 letras/números). Nada foi enviado.' -ForegroundColor Yellow
  $npsso = $null
  return
}

Write-Host 'Enviando para a TV e testando com a PSN...'
try {
  Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.SET_NPSSO -f 32 --es npsso $npsso)
} finally {
  $npsso = $null
  try { Set-Clipboard -Value ' ' } catch { }
  [GC]::Collect()
}
