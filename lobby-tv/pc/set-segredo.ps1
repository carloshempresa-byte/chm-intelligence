<#
  Entrega um segredo seu ao app Lobby na TV, sem deixar rastro no PC.
    -Item psn     NPSSO da PSN (64 caracteres)
    -Item claude  sessionKey do claude.ai (começa com sk-ant-)
    -Item grok    cookie "sso" do grok.com

  - O texto colado fica oculto e não vai para o histórico, nem para arquivo.
  - A área de transferência é limpa no final.
  - Na TV ele é guardado cifrado pelo chip de segurança (Android Keystore).
  - Só o adb entrega o segredo ao app; outros apps da TV não conseguem.

  Exemplos:
    .\set-segredo.ps1 -Item claude
    .\set-segredo.ps1 -Item grok -Clear
    .\set-segredo.ps1 -Status
#>
param(
  [ValidateSet('psn', 'claude', 'grok')][string]$Item = 'psn',
  [string]$Device,
  [switch]$Clear,
  [switch]$Status
)
$ErrorActionPreference = 'Stop'

$adb = Join-Path $env:LOCALAPPDATA 'Lobby\platform-tools\adb.exe'
if (-not (Test-Path $adb)) { $adb = 'adb' }

if (-not $Device) {
  $Device = (& $adb devices | Select-String '^\S+\s+device$' | Select-Object -First 1) -replace '\s+device$', ''
  if (-not $Device) { Write-Host 'Nenhuma TV conectada ao adb. Conecte primeiro (adb connect IP:PORTA).' -ForegroundColor Yellow; return }
} else {
  & $adb connect $Device | Out-Null
}
$receiver = 'app.lobby.tv/.NpssoReceiver'

function Show-Result($out) {
  $line = ($out | Select-String 'data=') -join ''
  if ($line -match 'data="([^"]*)"') { $msg = $Matches[1] } else { $msg = ($out -join ' ') }
  if ($msg -like 'ok*') { Write-Host $msg -ForegroundColor Green } else { Write-Host $msg -ForegroundColor Yellow }
}

if ($Status) {
  Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.STATUS -f 32)
  return
}
if ($Clear) {
  if ($Item -eq 'psn') { Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.CLEAR_NPSSO -f 32) }
  else { Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.CLEAR_SECRET -f 32 --es key $Item) }
  return
}

$names = @{ psn = 'NPSSO da PSN'; claude = 'sessionKey do Claude'; grok = 'cookie sso do Grok' }
Write-Host ''
Write-Host ("Cole o {0} e tecle Enter. Ele não vai aparecer na tela." -f $names[$Item]) -ForegroundColor Cyan
$secure = Read-Host -AsSecureString $names[$Item]
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $value = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr).Trim().Trim('"')
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}

# Só caracteres seguros para a linha de comando do adb
if ($value -notmatch '^[A-Za-z0-9_\-\.]+$') {
  Write-Host 'O valor tem caracteres inesperados (copie só o valor, sem o nome do cookie). Nada foi enviado.' -ForegroundColor Yellow
  $value = $null
  return
}

Write-Host 'Enviando para a TV e testando...'
try {
  if ($Item -eq 'psn') {
    Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.SET_NPSSO -f 32 --es npsso $value)
  } else {
    Show-Result (& $adb -s $Device shell am broadcast -n $receiver -a app.lobby.tv.SET_SECRET -f 32 --es key $Item --es value $value)
  }
} finally {
  $value = $null
  try { Set-Clipboard -Value ' ' } catch { }
  [GC]::Collect()
}
