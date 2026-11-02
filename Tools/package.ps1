param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
python "$PSScriptRoot\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw '50 GiB storage reserve reached'}
if (!(Test-Path "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat")) {throw 'Engine installation not ready'}
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Project" -noP4 -platform=Win64 -clientconfig=Development -build -cook -map=/Game/Maps/Bootstrap -stage -pak -archive "-archivedirectory=$PSScriptRoot\..\Build"
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
