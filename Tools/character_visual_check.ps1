param([string]$EngineRoot='D:\UE_5.5',[switch]$Packaged,[string[]]$Views=@('Front','Face','Gameplay'))
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Environment\project_environment.ps1"
$Game="$EngineRoot\Engine\Binaries\Win64\UnrealEditor.exe"
$GameArgs=@("$TaskProjectRoot\GTA_MUNDI.uproject")
if ($Packaged) {
 $Game=Join-Path $TaskProjectRoot 'Build\Windows\GTA_MUNDI\Binaries\Win64\GTA_MUNDI.exe'
 $GameArgs=@()
}
$Run=Join-Path $TaskProjectRoot ('Saved\CharacterVisualTests\'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
foreach($View in $Views) {
 $ViewDir=Join-Path $Run $View
 New-Item -ItemType Directory -Path $ViewDir -Force | Out-Null
 $Extra=@()
 if ($View -ne 'Gameplay') {$Extra=@("-CharacterView=$View")}
 $Commands='t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,sg.ShadowQuality 2,sg.PostProcessQuality 1,sg.ResolutionQuality 100'
 if ($View -ne 'Gameplay') {$Commands+=',showhud'}
 & $Game @GameArgs /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 -CaptureAfter=35 -ExitAfter=40 "-UserDir=$ViewDir" "-ZenDataPath=$TaskZenRoot" "-ExecCmds=$Commands" -NoSplash -unattended @Extra | Out-Null
 if ($LASTEXITCODE -ne 0) {throw "Character view failed: $View"}
 $Capture=Get-ChildItem "$ViewDir\Saved\Screenshots" -Recurse -Filter '*.png' -ErrorAction SilentlyContinue | Select-Object -First 1
 if (!$Capture) {throw "Character view did not produce a screenshot: $ViewDir"}
 Write-Output "$View : $($Capture.FullName)"
}
