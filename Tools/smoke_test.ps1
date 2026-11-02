param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
$Project=(Resolve-Path (Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject')).Path
$Report=Join-Path $PSScriptRoot '..\Saved\TestReports'
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $Project /Game/Maps/Bootstrap -game -nullrhi -nosound -unattended -nosplash '-ExecCmds=Automation RunTests GTA_MUNDI.PlayableSmoke' '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$Report" -log
if ($LASTEXITCODE -ne 0) {throw 'Unreal smoke test process failed; inspect Saved/Logs and Saved/TestReports'}
Write-Output 'Process finished; inspect automation report for test outcome before declaring success.'
