param([string]$EngineRoot='D:\UE_5.5',[switch]$Packaged)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Root=$TaskProjectRoot
$Game="$EngineRoot\Engine\Binaries\Win64\UnrealEditor.exe"
$GameArgs=@("$Root\GTA_MUNDI.uproject")
if ($Packaged) {
 $Game=Join-Path $Root 'Build\Windows\GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe'
 $GameArgs=@()
}
if (!(Test-Path -LiteralPath $Game)) {throw "Game executable missing: $Game"}
$Run=Join-Path $Root ('Saved\VisualTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $Run | Out-Null
& $Game @GameArgs /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 -CaptureAfter=155 -ExitAfter=175 -MeasurePerformance -BenchmarkWarmup=120 '-ExecCmds=t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 0,sg.PostProcessQuality 0,sg.ResolutionQuality 75,stat unit' "-UserDir=$Run" "-ZenDataPath=$TaskZenRoot" -NoSplash -unattended | Out-Null
if ($LASTEXITCODE -ne 0) {throw 'Visual check process failed'}
$Report=Join-Path $Run 'Saved\Diagnostics\runtime_benchmark.json'
$Capture=Get-ChildItem "$Run\Saved\Screenshots" -Recurse -Filter '*.png' -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$Capture -or !(Test-Path -LiteralPath $Report)) {throw "Visual check did not produce both a screenshot and a benchmark in $Run"}
Write-Output "Screenshot: $($Capture.FullName)"
Write-Output "Benchmark: $Report"
Get-Content -LiteralPath $Report -Raw
