param([string]$AdvertisedHost='127.0.0.1',[int]$AuthPort=8765,[int]$GamePort=7777,[switch]$ClosedRegistration)
$ErrorActionPreference='Stop'
$ProjectRoot=$PSScriptRoot
. "$ProjectRoot\Tools\Environment\project_environment.ps1"
if ($AdvertisedHost -notmatch '^[a-zA-Z0-9.-]{1,253}$') {throw 'Informe um IP ou nome de servidor valido.'}
$PackRoot=Join-Path $ProjectRoot 'Build\Windows'
$GameRoot=Join-Path $PackRoot 'GTA_MUNDI'
$Exe=Join-Path $GameRoot 'Binaries\Win64\GTA_MUNDI.exe'
if (!(Test-Path -LiteralPath $Exe) -or !(Test-Path -LiteralPath "$GameRoot\Data\generated\world.json")) {throw 'O pacote independente com os mapas ainda nao esta pronto.'}
$State=Join-Path $ProjectRoot 'Saved\NetworkServer'
New-Item -ItemType Directory -Path $State -Force | Out-Null
$AuthExe=Join-Path $PackRoot 'GTA_MUNDI_Contas.exe'
if (Test-Path -LiteralPath $AuthExe) {$AuthPrefix=@()}
else {$AuthExe=(Get-Command python.exe).Source;$AuthPrefix=@('"'+(Join-Path $ProjectRoot 'Tools\Network\account_service.py')+'"')}
$AuthArgs=$AuthPrefix+@('--root',('"'+$GameRoot+'"'),'--state-dir',('"'+$State+'"'),'--port',$AuthPort,'--game-port',$GamePort)
if ($ClosedRegistration) {$AuthArgs+='--closed-registration'}
$Auth=$null;$Game=$null
try {
 $Init=Start-Process -FilePath $AuthExe -ArgumentList ($AuthArgs+@('--init-only')) -WindowStyle Hidden -PassThru -Wait
 if ($Init.ExitCode -ne 0) {throw 'Falha ao preparar o servico de contas.'}
 $InvitePath=Join-Path $State 'server-invite.json'
 $Invite=Get-Content -LiteralPath $InvitePath -Raw | ConvertFrom-Json
 $Invite.server=$AdvertisedHost
 $PublicInvite=Join-Path $ProjectRoot 'Saved\Network\servidor.json'
 New-Item -ItemType Directory -Path (Split-Path -Parent $PublicInvite) -Force | Out-Null
 $Invite | ConvertTo-Json | Set-Content -LiteralPath $PublicInvite -Encoding utf8
 $GameLog=Join-Path $State 'game-server.log'
 $GameArgs=@('/Game/Maps/Bootstrap','-server','-nullrhi','-nosound','-unattended','-forcelogflush',"-port=$GamePort",('"-AuthTicketDir='+$State+'\Tickets"'),('"-AbsLog='+$GameLog+'"'))
 $Game=Start-Process -FilePath $Exe -ArgumentList $GameArgs -WorkingDirectory $PackRoot -WindowStyle Hidden -PassThru
 $Deadline=(Get-Date).AddMinutes(15)
 do {
  if ($Game.HasExited -or (Get-Date) -gt $Deadline) {throw "Servidor nao abriu a porta UDP $GamePort. Consulte $GameLog"}
  Start-Sleep -Seconds 1
 } until ((Test-Path -LiteralPath $GameLog) -and (Select-String -LiteralPath $GameLog -SimpleMatch "listening on port $GamePort" -Quiet))
 $Auth=Start-Process -FilePath $AuthExe -ArgumentList $AuthArgs -WindowStyle Hidden -PassThru
 Write-Host "Servidor GTA MUNDI: jogo UDP $GamePort, contas HTTPS TCP $AuthPort."
 Write-Host "Convite para jogadores: $PublicInvite"
 Write-Host 'Mantenha esta janela aberta. Ctrl+C encerra os dois processos do servidor.'
 while (!$Game.HasExited -and !$Auth.HasExited) {Start-Sleep -Seconds 1}
 throw 'Um processo do servidor encerrou. Consulte o log do jogo em Saved/NetworkServer.'
} finally {
 foreach($Process in @($Game,$Auth)) {if ($null -ne $Process -and !$Process.HasExited) {$Process.Kill()}}
}
