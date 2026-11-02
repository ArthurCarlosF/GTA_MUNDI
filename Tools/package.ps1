param([Parameter(Mandatory=$true)][string]$EngineRoot)
$ErrorActionPreference='Stop'
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Project" -noP4 -platform=Win64 -clientconfig=Development -build -cook -map=/Game/Maps/Bootstrap -stage -pak -archive "-archivedirectory=$PSScriptRoot\..\Build"
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
