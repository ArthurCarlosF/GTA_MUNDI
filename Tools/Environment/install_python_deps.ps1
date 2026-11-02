$ErrorActionPreference='Stop'
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
python "$Root\Tools\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw '50 GiB reserve reached'}
$env:TEMP=Join-Path $Root 'Dependencies\Temp';$env:TMP=$env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
python -m pip install --disable-pip-version-check --no-cache-dir --target "$Root\Dependencies\python" -r "$PSScriptRoot\requirements.txt"
if ($LASTEXITCODE -ne 0) {throw 'Project-local Python dependencies could not be installed'}
