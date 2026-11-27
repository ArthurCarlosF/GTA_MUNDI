param([string]$EngineRoot='D:\UE_5.5',[switch]$Packaged,[switch]$Vehicle)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Game="$EngineRoot\Engine\Binaries\Win64\UnrealEditor.exe"
$GameArgs=@("$TaskProjectRoot\GTA_MUNDI.uproject")
if($Packaged){$Game=Join-Path $TaskProjectRoot 'Build\Windows\GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe';$GameArgs=@()}
$Run=Join-Path $TaskProjectRoot ('Saved\ConnectionTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $Run -Force | Out-Null
$TestName=if($Vehicle){'GTA_MUNDI.ConnectionVehicleSmoke'}else{'GTA_MUNDI.ConnectionSmoke'}
$Commands="t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 2,sg.PostProcessQuality 1,sg.ResolutionQuality 100,Automation RunTests $TestName"
& $Game @GameArgs /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 "-UserDir=$Run" "-ZenDataPath=$TaskZenRoot" "-ExecCmds=$Commands" -NoSplash -unattended '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$Run\Report" | Out-Null
if($LASTEXITCODE -ne 0){throw "Connection check failed: $Run"}
$Results=Get-Content -LiteralPath "$Run\Report\index.json" -Raw | ConvertFrom-Json
$Test=@($Results.tests | Where-Object fullTestPath -eq $TestName)
if($Test.Count -ne 1 -or $Test[0].state -ne 'Success'){throw "Connection automation did not pass: $Run"}
Get-ChildItem "$Run\Saved\Screenshots" -Recurse -Filter '*.png' | Select-Object -ExpandProperty FullName
