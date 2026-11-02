$ErrorActionPreference='Stop'
$ProjectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$LocalToolchain=Join-Path $ProjectRoot 'Dependencies\MSVC\VC\Tools\MSVC\14.38.33130'
if (!(Test-Path "$LocalToolchain\include\cmath")) {throw 'Run portable_msvc.py first'}
# oldnames is supplied in Microsoft's matching OneCore package; share that exact version.
if (!(Test-Path "$LocalToolchain\lib\x64\oldnames.lib")) {Copy-Item -LiteralPath "$LocalToolchain\lib\onecore\x64\oldnames.lib" -Destination "$LocalToolchain\lib\x64\oldnames.lib"}
$Registered='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC\14.38.33130'
if (!(Test-Path $Registered)) {New-Item -ItemType Junction -Path $Registered -Target $LocalToolchain | Out-Null}
if (!(Test-Path "$Registered\include\cmath")) {throw 'Unreal toolchain discovery path unavailable'}
Write-Output "MSVC 14.38 available to Unreal at $Registered; files remain on D:"
