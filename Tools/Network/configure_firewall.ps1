#Requires -RunAsAdministrator
param(
 [ValidateRange(1,65535)][int]$AuthPort=18765,
 [ValidateRange(1,65535)][int]$GamePort=7777,
 [switch]$Internet
)

$ErrorActionPreference='Stop'
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Distribution=Join-Path $Root 'Build\Windows'
$RemoteAddress='LocalSubnet'
if ($Internet) {$RemoteAddress='Any'}
$Rules=@(
 @{Name="GTA_MUNDI_UDP_$GamePort"; DisplayName='GTA MUNDI - jogo'; Protocol='UDP'; LocalPort=$GamePort; Program=(Join-Path $Distribution 'GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe')},
 @{Name="GTA_MUNDI_TCP_$AuthPort"; DisplayName='GTA MUNDI - contas HTTPS'; Protocol='TCP'; LocalPort=$AuthPort; Program=(Join-Path $Distribution 'GTA_MUNDI_Contas.exe')}
)

$Existing=@{}
foreach ($Rule in $Rules) {
 if (!(Test-Path -LiteralPath $Rule.Program -PathType Leaf)) {throw "Executavel ausente. Empacote o jogo primeiro. $($Rule.Program)"}
 $Previous=Get-NetFirewallRule -Name $Rule.Name -PolicyStore PersistentStore -ErrorAction SilentlyContinue
 if ($Previous) {
  $ProgramFilter=$Previous | Get-NetFirewallApplicationFilter
  $PortFilter=$Previous | Get-NetFirewallPortFilter
  if ($ProgramFilter.Program -ne $Rule.Program -or $PortFilter.Protocol -ne $Rule.Protocol -or @($PortFilter.LocalPort) -notcontains [string]$Rule.LocalPort) {
   throw "O nome de regra $($Rule.Name) pertence a outra configuracao."
  }
  $Existing[$Rule.Name]=$Previous
 }
}

foreach ($Rule in $Rules) {
 if ($Existing.ContainsKey($Rule.Name)) {
  $Existing[$Rule.Name] | Set-NetFirewallRule -Enabled True -Direction Inbound -Profile Private -Action Allow -RemoteAddress $RemoteAddress | Out-Null
 } else {
  New-NetFirewallRule @Rule -PolicyStore PersistentStore -Enabled True -Direction Inbound -Profile Private -Action Allow -RemoteAddress $RemoteAddress | Out-Null
 }
}

Write-Output "Firewall configurado para o GTA MUNDI no perfil Particular, UDP $GamePort e TCP $AuthPort."
