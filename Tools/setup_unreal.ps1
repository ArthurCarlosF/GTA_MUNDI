param([string]$EngineRoot='D:\UE_5.5')
$ErrorActionPreference='Stop'
$Project=Join-Path $PSScriptRoot '..\GTA_MUNDI.uproject'
python "$PSScriptRoot\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw '50 GiB storage reserve reached'}
if (!(Test-Path "$EngineRoot\Engine\Build\BatchFiles\Build.bat")) {throw "Unreal installation not ready: $EngineRoot"}
& "$PSScriptRoot\Environment\register_toolchain.ps1"
$ProjectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:TEMP=Join-Path $ProjectRoot 'Dependencies\Temp'
$env:TMP=$env:TEMP
$env:UE_LocalDataCachePath=Join-Path $ProjectRoot 'DerivedDataCache'
New-Item -ItemType Directory -Path $env:TEMP,$env:UE_LocalDataCachePath -Force | Out-Null
$ConfigDir=Join-Path $ProjectRoot 'Saved\UnrealBuildTool'
New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null
Copy-Item -LiteralPath "$PSScriptRoot\Environment\BuildConfiguration.xml" -Destination "$ConfigDir\BuildConfiguration.xml" -Force
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" GTA_MUNDIEditor Win64 Development "-Project=$Project" -WaitMutex '-Compiler=VisualStudio2022' '-CompilerVersion=14.38.33130' -MaxParallelActions=2 -NoUBA
if ($LASTEXITCODE -ne 0) { throw 'Unreal compilation failed' }
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $Project "-ExecutePythonScript=$PSScriptRoot\create_map.py" -unattended -nullrhi -nosplash
if ($LASTEXITCODE -ne 0) { throw 'Map creation failed' }
