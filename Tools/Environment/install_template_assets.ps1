param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Source=Join-Path $EngineRoot 'Templates\TemplateResources\High\Characters\Content'
$Destination=Join-Path $Root 'Content\Characters'
if (!(Test-Path $Source)) {throw 'Official character templates are not installed'}
$Files=Get-ChildItem -LiteralPath $Source -Recurse -File
$Bytes=($Files | Measure-Object Length -Sum).Sum
$Free=([System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($Destination))).AvailableFreeSpace
if ($Free-$Bytes -le 50GB) {throw 'Character assets would breach the 50 GiB reserve'}
foreach ($File in $Files) {
 $Relative=$File.FullName.Substring($Source.Length).TrimStart('\')
 $Target=Join-Path $Destination $Relative
 if (!(Test-Path -LiteralPath $Target)) {
  New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
  Copy-Item -LiteralPath $File.FullName -Destination $Target
 }
}
Write-Output "Official character assets prepared: $($Files.Count) files, $([math]::Round($Bytes/1MB,1)) MiB. Existing project edits preserved."
