param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:UE_LocalDataCachePath=Join-Path $Root 'DerivedDataCache'
$env:TEMP=Join-Path $Root 'Dependencies\Temp';$env:TMP=$env:TEMP
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor.exe" "$Root\GTA_MUNDI.uproject" /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 -CaptureAfter=155 -ExitAfter=175 -MeasurePerformance -BenchmarkWarmup=120 '-ExecCmds=t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 0,sg.PostProcessQuality 0,sg.ResolutionQuality 75,stat unit' "-ZenDataPath=$TaskZenRoot" -NoSplash -unattended | Out-Null
if ($LASTEXITCODE -ne 0) {throw 'Visual check process failed'}
Get-ChildItem "$Root\Saved\Screenshots" -Recurse -Filter '*.png' | Sort-Object LastWriteTime -Descending | Select-Object -First 1 FullName
