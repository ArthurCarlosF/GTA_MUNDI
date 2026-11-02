param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
python "$PSScriptRoot\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw 'Storage reserve reached'}
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$TaskProjectRoot\GTA_MUNDI.uproject" -run=pythonscript "-script=$PSScriptRoot\create_map.py" "-ZenDataPath=$TaskZenRoot" -unattended -nullrhi -nosplash -stdout -FullStdOutLogOutput
if ($LASTEXITCODE -ne 0) {throw 'Editor content preparation failed'}
