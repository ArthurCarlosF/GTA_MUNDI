@echo off
setlocal
set "TEMP=%~dp0Dependencies\Temp"
set "TMP=%TEMP%"
if not exist "%TEMP%" mkdir "%TEMP%"
if exist "%~dp0Build\Windows\GTA_MUNDI.exe" if exist "%~dp0Build\Windows\GTA_MUNDI\Data\generated\world.json" (
 start "GTA MUNDI" "%~dp0Build\Windows\GTA_MUNDI.exe" -d3d11 -windowed -ResX=1280 -ResY=720 "-UserDir=%~dp0."
 exit /b 0
)
set "UE_LocalDataCachePath=%~dp0DerivedDataCache"
set "UE-LocalDataCachePath=%~dp0DerivedDataCache"
set "UE-ZenDataPath=%~dp0DerivedDataCache\Zen"
set "UE-ZenSubprocessDataPath=%~dp0DerivedDataCache\Zen"
if not exist "D:\UE_5.5\Engine\Binaries\Win64\UnrealEditor.exe" (
 echo A Unreal Engine 5.5.4 ainda nao terminou de instalar em D:\UE_5.5.
 pause
 exit /b 1
)
if not exist "%~dp0Binaries\Win64\UnrealEditor-GTA_MUNDI.dll" (
 echo Primeiro execute Tools\setup_unreal.ps1 para compilar e preparar o mapa.
 pause
 exit /b 1
)
start "GTA MUNDI" "D:\UE_5.5\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0GTA_MUNDI.uproject" /Game/Maps/Bootstrap -game -d3d11 -windowed -ResX=1280 -ResY=720 -NoSplash "-UserDir=%~dp0."
