param([string]$EngineRoot='D:\UE_5.5',[switch]$ReuseCooked)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
python "$PSScriptRoot\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw '50 GiB storage reserve reached'}
if (!(Test-Path "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat")) {throw 'Engine installation not ready'}
$CookArgs=@('-cook','-iterate')
if ($ReuseCooked) {
 if (!(Test-Path -LiteralPath "$TaskProjectRoot\Saved\Cooked\Windows\GTA_MUNDI\AssetRegistry.bin")) {throw 'No existing Windows cook to reuse'}
 $CookArgs=@('-skipcook')
}
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Project" -noP4 -platform=Win64 -clientconfig=Development -build @CookArgs -map=/Game/Maps/Bootstrap -stage -pak -prereqs -archive "-archivedirectory=$PSScriptRoot\..\Build" '-ubtargs=-Compiler=VisualStudio2022 -CompilerVersion=14.38.33130 -MaxParallelActions=1 -NoUBA -NoUBALocal'
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Packaged=Join-Path $Root 'Build\Windows\GTA_MUNDI'
if (Test-Path $Packaged) {
 Copy-Item -LiteralPath "$Root\CREDITS.md" -Destination "$Packaged\CREDITS.md" -Force
 Copy-Item -LiteralPath "$Root\Data\Copernicus_DEM_License.pdf" -Destination "$Packaged\Copernicus_DEM_License.pdf" -Force
 Copy-Item -LiteralPath "$Root\Data\licenses\Microsoft_Rocketbox_LICENSE.txt" -Destination "$Packaged\Microsoft_Rocketbox_LICENSE.txt" -Force
 New-Item -ItemType Directory -Path "$Packaged\Data\references" -Force | Out-Null
 foreach($Source in 'aerial_sources.json','protagonist_sources.json','roads_sources.json','road_photo_observations.json','road_source_inventory.json','road_photo_review_audit.json','road_sequence_audit.json','road_sequence_selection_1.json','road_sequence_selection_2.json','road_sequence_review_1.json','road_sequence_review_2.json') {
  Copy-Item -LiteralPath "$Root\Data\references\$Source" -Destination "$Packaged\Data\references\$Source" -Force
 }
}
python "$PSScriptRoot\verify_distribution.py" --install-missing
if ($LASTEXITCODE -ne 0) {throw 'Dados geograficos do pacote nao passaram na verificacao'}
foreach($Name in 'GTA_MUNDI_Entrar.exe','GTA_MUNDI_Contas.exe') {
 $Binary=Join-Path $Root "Build\NetworkTools\$Name"
 if (!(Test-Path -LiteralPath $Binary)) {throw "Execute Tools/Network/build_launchers.ps1 para gerar $Name"}
 Copy-Item -LiteralPath $Binary -Destination "$Root\Build\Windows\$Name" -Force
}
