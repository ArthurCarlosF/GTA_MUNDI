param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Project=(Resolve-Path (Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject')).Path
$Report=Join-Path $PSScriptRoot '..\Saved\TestReports'
$TestStartedUtc=(Get-Date).ToUniversalTime().AddSeconds(-1)
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $Project /Game/Maps/Bootstrap -game -nullrhi -nosound -unattended -nosplash '-ExecCmds=t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,Automation RunTests GTA_MUNDI.PlayableSmoke' '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$Report" "-ZenDataPath=$TaskZenRoot" -stdout -FullStdOutLogOutput
if ($LASTEXITCODE -ne 0) {throw 'Unreal smoke test process failed; inspect Saved/Logs and Saved/TestReports'}
$ReportFile=Join-Path $Report 'index.json'
if (!(Test-Path $ReportFile) -or (Get-Item $ReportFile).LastWriteTimeUtc -lt $TestStartedUtc) {throw 'No fresh automation report was produced'}
$Results=Get-Content -LiteralPath $ReportFile -Raw | ConvertFrom-Json
$Tests=@($Results.tests | Where-Object fullTestPath -eq 'GTA_MUNDI.PlayableSmoke')
if ($Tests.Count -ne 1 -or $Tests[0].state -ne 'Success') {throw 'PlayableSmoke failed; inspect Saved/TestReports/index.json'}
Write-Output 'GTA_MUNDI.PlayableSmoke: Success'
