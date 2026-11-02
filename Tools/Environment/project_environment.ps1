$TaskProjectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$TaskCacheRoot=Join-Path $TaskProjectRoot 'DerivedDataCache'
$TaskZenRoot=Join-Path $TaskCacheRoot 'Zen'
$env:TEMP=Join-Path $TaskProjectRoot 'Dependencies\Temp';$env:TMP=$env:TEMP
Set-Item -Path 'Env:UE-LocalDataCachePath' -Value $TaskCacheRoot
Set-Item -Path 'Env:UE-ZenDataPath' -Value $TaskZenRoot
Set-Item -Path 'Env:UE-ZenSubprocessDataPath' -Value $TaskZenRoot
New-Item -ItemType Directory -Path $env:TEMP,$TaskCacheRoot,$TaskZenRoot -Force | Out-Null
