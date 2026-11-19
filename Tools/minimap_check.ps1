param([string]$EngineRoot='D:\UE_5.5',[switch]$Packaged,[switch]$NoNetwork)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Game="$EngineRoot\Engine\Binaries\Win64\UnrealEditor.exe"
$GameArgs=@("$TaskProjectRoot\GTA_MUNDI.uproject")
if ($Packaged) {$Game=Join-Path $TaskProjectRoot 'Build\Windows\GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe';$GameArgs=@()}
$Run=Join-Path $TaskProjectRoot ('Saved\MinimapTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $Run -Force | Out-Null
$Extra=@()
if ($NoNetwork) {
 $Extra=@('-NoMinimapNetwork','-CaptureAfter=35','-ExitAfter=40')
 $Commands='t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 0,sg.PostProcessQuality 0,sg.ResolutionQuality 100'
} else {$Commands='t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 0,sg.PostProcessQuality 0,sg.ResolutionQuality 100,Automation RunTests GTA_MUNDI.MinimapSmoke';$Extra=@('-TestExit=Automation Test Queue Empty',"-ReportExportPath=$Run\Report")}
& $Game @GameArgs /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 "-UserDir=$Run" "-ZenDataPath=$TaskZenRoot" "-ExecCmds=$Commands" -NoSplash -unattended @Extra | Out-Null
if ($LASTEXITCODE -ne 0) {throw "Minimap check failed: $Run"}
if (!$NoNetwork) {
 $Results=Get-Content -LiteralPath "$Run\Report\index.json" -Raw | ConvertFrom-Json
 $Test=@($Results.tests | Where-Object fullTestPath -eq 'GTA_MUNDI.MinimapSmoke')
 if ($Test.Count -ne 1 -or $Test[0].state -ne 'Success') {throw "Minimap automation did not pass: $Run"}
}
$Captures=@(Get-ChildItem "$Run\Saved\Screenshots" -Recurse -Filter '*.png' -ErrorAction SilentlyContinue)
if ($Captures.Count -lt $(if($NoNetwork){1}else{3})) {throw "Missing minimap screenshots: $Run"}
$Captures | Select-Object -ExpandProperty FullName
