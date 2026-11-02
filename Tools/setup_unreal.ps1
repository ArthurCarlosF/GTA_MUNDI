param([Parameter(Mandatory=$true)][string]$EngineRoot)
$ErrorActionPreference='Stop'
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" GTA_MUNDIEditor Win64 Development "-Project=$Project" -WaitMutex
if ($LASTEXITCODE -ne 0) { throw 'Unreal compilation failed' }
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $Project "-ExecutePythonScript=$PSScriptRoot\create_map.py" -unattended -nullrhi -nosplash
if ($LASTEXITCODE -ne 0) { throw 'Map creation failed' }
