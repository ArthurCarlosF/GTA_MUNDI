param([string]$EngineRoot='D:\UE_5.5',[switch]$AllowVerificationBuild,[switch]$SkipContentPreparation)
$ErrorActionPreference='Stop'
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
python "$PSScriptRoot\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw '50 GiB storage reserve reached'}
if (!(Test-Path "$EngineRoot\Engine\Build\BatchFiles\Build.bat")) {throw "Unreal installation not ready: $EngineRoot"}
$InstallRegistry='C:\ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat'
if (Test-Path $InstallRegistry) {
 $RegisteredInstalls=(Get-Content -LiteralPath $InstallRegistry -Raw | ConvertFrom-Json).InstallationList
 if (!($RegisteredInstalls | Where-Object { $_.InstallLocation.TrimEnd('\') -eq $EngineRoot.TrimEnd('\') })) {
  if (!$AllowVerificationBuild -or !(Test-Path "$EngineRoot\Engine\Source\UnrealEditor.Target.cs")) {throw 'Epic Launcher has not finalized this Engine installation yet; wait for completion before compiling.'}
  Write-Output 'Explicit verification-stage build: Engine file relocation already confirmed complete.'
 }
}
& "$PSScriptRoot\Environment\register_toolchain.ps1"
& "$PSScriptRoot\Environment\install_template_assets.ps1" -EngineRoot $EngineRoot
$ProjectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:TEMP=Join-Path $ProjectRoot 'Dependencies\Temp'
$env:TMP=$env:TEMP
$env:UE_LocalDataCachePath=Join-Path $ProjectRoot 'DerivedDataCache'
New-Item -ItemType Directory -Path $env:TEMP,$env:UE_LocalDataCachePath -Force | Out-Null
$ConfigDir=Join-Path $ProjectRoot 'Saved\UnrealBuildTool'
New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null
Copy-Item -LiteralPath "$PSScriptRoot\Environment\BuildConfiguration.xml" -Destination "$ConfigDir\BuildConfiguration.xml" -Force
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" GTA_MUNDIEditor Win64 Development "-Project=$Project" -WaitMutex '-Compiler=VisualStudio2022' '-CompilerVersion=14.38.33130' -MaxParallelActions=2 -NoUBA -NoUBALocal
if ($LASTEXITCODE -ne 0) { throw 'Unreal compilation failed' }
if (!$SkipContentPreparation) {& "$PSScriptRoot\prepare_editor_content.ps1" -EngineRoot $EngineRoot}
