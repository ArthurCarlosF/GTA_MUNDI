param([string]$EngineRoot='D:\UE_5.5',[switch]$WorldOnly,[switch]$Packaged)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Project=(Resolve-Path (Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject')).Path
$Test='GTA_MUNDI.PlayableSmoke'
$Report=Join-Path $PSScriptRoot '..\Saved\TestReports'
$Extra=@()
$Executable="$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$LaunchArgs=@($Project)
if ($Packaged) {
 if ($WorldOnly) {throw 'Use the editor build for the isolated world persistence test.'}
 $Executable=Join-Path $TaskProjectRoot 'Build\Windows\GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe'
 $LaunchArgs=@()
 $Run=Join-Path $TaskProjectRoot ('Saved\PackagedTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
 New-Item -ItemType Directory -Path $Run -Force | Out-Null
 $Report=Join-Path $Run 'Report'
 $Extra=@("-UserDir=$Run")
}
if ($WorldOnly) {
 $Test='GTA_MUNDI.WorldSmoke'
 $Run=Join-Path $TaskProjectRoot ('Saved\WorldTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
 New-Item -ItemType Directory -Path $Run -Force | Out-Null
 $Report=Join-Path $Run 'Report'
 $Extra=@("-UserDir=$Run")
}
$TestStartedUtc=(Get-Date).ToUniversalTime().AddSeconds(-1)
& $Executable @LaunchArgs /Game/Maps/Bootstrap -game -nullrhi -nosound -unattended -nosplash "-ExecCmds=t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,Automation RunTests $Test" '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$Report" "-ZenDataPath=$TaskZenRoot" -stdout -FullStdOutLogOutput @Extra | Write-Output
if ($LASTEXITCODE -ne 0) {throw 'Unreal smoke test process failed; inspect Saved/Logs and Saved/TestReports'}
$ReportFile=Join-Path $Report 'index.json'
if (!(Test-Path $ReportFile) -or (Get-Item $ReportFile).LastWriteTimeUtc -lt $TestStartedUtc) {throw 'No fresh automation report was produced'}
$Results=Get-Content -LiteralPath $ReportFile -Raw | ConvertFrom-Json
$Tests=@($Results.tests | Where-Object fullTestPath -eq $Test)
if ($Tests.Count -ne 1 -or $Tests[0].state -ne 'Success') {throw "$Test failed. See $ReportFile"}
Write-Output "$($Test): Success"
