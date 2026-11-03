param(
 [string]$AdvertisedHost,
 [ValidateRange(1,65535)][int]$AuthPort=18765,
 [ValidateRange(1,65535)][int]$GamePort=7777,
 [switch]$ClosedRegistration
)
$ErrorActionPreference='Stop'
$ProjectRoot=$PSScriptRoot
. "$ProjectRoot\Tools\Environment\project_environment.ps1"
if ($AdvertisedHost -and $AdvertisedHost -notmatch '^[a-zA-Z0-9.-]{1,253}$') {throw 'Informe um IP ou nome de servidor valido.'}
$PackRoot=Join-Path $ProjectRoot 'Build\Windows'
$GameRoot=Join-Path $PackRoot 'GTA_MUNDI'
$Exe=Join-Path $GameRoot 'Binaries\Win64\GTA_MUNDI.exe'
if (!(Test-Path -LiteralPath $Exe) -or !(Test-Path -LiteralPath "$GameRoot\Data\generated\world.json")) {throw 'O pacote independente com os mapas ainda nao esta pronto.'}
$PrimaryNetwork=Get-NetIPConfiguration -ErrorAction SilentlyContinue | Where-Object { $_.IPv4DefaultGateway -and $_.IPv4Address } | Select-Object -First 1
$LanHost='127.0.0.1'
if ($PrimaryNetwork) {$LanHost=@($PrimaryNetwork.IPv4Address)[0].IPAddress}
if (!$AdvertisedHost) {$AdvertisedHost=$LanHost}

function Test-AccountsPort {
 $Client=[System.Net.Sockets.TcpClient]::new()
 try {
  $Connection=$Client.ConnectAsync([System.Net.IPAddress]::Loopback,$AuthPort)
  return $Connection.Wait(500) -and $Client.Connected
 } catch {
  return $false
 } finally {
  $Client.Dispose()
 }
}

if (Test-AccountsPort) {throw "A porta TCP $AuthPort ja esta em uso."}
$State=Join-Path $ProjectRoot 'Saved\NetworkServer'
New-Item -ItemType Directory -Path $State -Force | Out-Null
$AuthExe=Join-Path $PackRoot 'GTA_MUNDI_Contas.exe'
$UseFrozenAuth=Test-Path -LiteralPath $AuthExe
if ($UseFrozenAuth) {$AuthPrefix=@()}
else {
 $AuthExe=(Get-Command python.exe).Source
 $AuthPrefix=@('"'+(Join-Path $ProjectRoot 'Tools\Network\account_service.py')+'"')
}
$AuthArgs=$AuthPrefix+@('--root',('"'+$GameRoot+'"'),'--state-dir',('"'+$State+'"'),'--host','0.0.0.0','--port',$AuthPort,'--game-port',$GamePort)
if ($ClosedRegistration) {$AuthArgs+='--closed-registration'}
$Auth=$null;$Game=$null
try {
 $Init=Start-Process -FilePath $AuthExe -ArgumentList ($AuthArgs+@('--init-only')) -WindowStyle Hidden -PassThru -Wait
 if ($Init.ExitCode -ne 0) {throw 'Falha ao preparar o servico de contas.'}
 $InvitePath=Join-Path $State 'server-invite.json'
 $Invite=Get-Content -LiteralPath $InvitePath -Raw | ConvertFrom-Json
 $Started=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
 $GameLog=Join-Path $State "game-server-$Started.log"
 $GameArgs=@('/Game/Maps/Bootstrap?listen','-HeadlessHost','-nullrhi','-nosound','-unattended',"-port=$GamePort",('"-UserDir='+$State+'\GameUser"'),('"-AuthTicketDir='+$State+'\Tickets"'),('"-AbsLog='+$GameLog+'"'))
 $Game=Start-Process -FilePath $Exe -ArgumentList $GameArgs -WorkingDirectory $PackRoot -WindowStyle Hidden -PassThru
 $Deadline=(Get-Date).AddMinutes(15)
 do {
  if ($Game.HasExited -or (Get-Date) -gt $Deadline) {throw "Servidor nao abriu a porta UDP $GamePort. Consulte $GameLog"}
  Start-Sleep -Seconds 1
 } until ((Test-Path -LiteralPath $GameLog) -and (Select-String -LiteralPath $GameLog -SimpleMatch "IpNetDriver listening on port $GamePort" -Quiet))
 $AccountsLog=Join-Path $State "accounts-$Started.log"
 $AccountsErrors=Join-Path $State "accounts-$Started.errors.log"
 $Auth=Start-Process -FilePath $AuthExe -ArgumentList $AuthArgs -RedirectStandardOutput $AccountsLog -RedirectStandardError $AccountsErrors -WindowStyle Hidden -PassThru
 $Deadline=(Get-Date).AddMinutes(3)
 while (!(Test-AccountsPort)) {
  if ($Auth.HasExited -or $Game.HasExited -or (Get-Date) -gt $Deadline) {throw "Contas HTTPS indisponiveis. Consulte $AccountsErrors"}
  Start-Sleep -Milliseconds 500
 }
 $Invite.server=$AdvertisedHost
 $PublicInvite=Join-Path $ProjectRoot 'Saved\Network\servidor.json'
 New-Item -ItemType Directory -Path (Split-Path -Parent $PublicInvite) -Force | Out-Null
 $Invite | ConvertTo-Json | Set-Content -LiteralPath $PublicInvite -Encoding utf8
 Write-Host "Servidor GTA MUNDI: jogo UDP $GamePort, contas HTTPS TCP $AuthPort."
 Write-Host "Convite para jogadores: $PublicInvite"
 if ($LanHost -ne $AdvertisedHost -and $LanHost -ne '127.0.0.1') {
  $Invite.server=$LanHost
  $LanInvite=Join-Path $ProjectRoot 'Saved\Network\servidor-lan.json'
  $Invite | ConvertTo-Json | Set-Content -LiteralPath $LanInvite -Encoding utf8
  Write-Host "Convite para a rede local: $LanInvite"
 }
 Write-Host 'Mantenha esta janela aberta. Ctrl+C encerra os dois processos do servidor.'
 while (!$Game.HasExited -and !$Auth.HasExited) {Start-Sleep -Seconds 1}
 throw 'Um processo do servidor encerrou. Consulte o log do jogo em Saved/NetworkServer.'
} finally {
 if ($null -ne $Game -and !$Game.HasExited) {$Game.Kill()}
 if ($null -ne $Auth -and !$Auth.HasExited) {
  if ($UseFrozenAuth) {& taskkill.exe /PID $Auth.Id /T /F | Out-Null}
  else {$Auth.Kill()}
 }
}
