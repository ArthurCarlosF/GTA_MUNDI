param([Parameter(Mandatory=$true)][ValidateRange(1,12000)][int]$RadiusMeters)
$ErrorActionPreference='Stop'
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $Root
try {
 python Tools/disk_guard.py
 if ($LASTEXITCODE -ne 0) {throw 'Storage reserve reached'}
 $Before=(Get-FileHash -LiteralPath 'Data/osm_provenance.json' -Algorithm SHA256).Hash
 python Tools/download_region.py --radius-m $RadiusMeters
 if ($LASTEXITCODE -ne 0) {throw 'Geographic expansion failed'}
 if ((Test-Path 'Data/generated/world.json') -and ((Get-FileHash -LiteralPath 'Data/osm_provenance.json' -Algorithm SHA256).Hash -eq $Before)) {Write-Output 'Requested coverage already exists; generated regions preserved.';return}
 python Tools/download_dem.py
 if ($LASTEXITCODE -ne 0) {throw 'Elevation acquisition failed'}
 python Tools/prepare_world.py
 if ($LASTEXITCODE -ne 0) {throw 'Tile compilation failed'}
 python Tools/refine_spawn.py
 if ($LASTEXITCODE -ne 0) {throw 'Spawn refinement failed'}
 python Tools/prepare_npc_routes.py
 if ($LASTEXITCODE -ne 0) {throw 'Pedestrian routes failed'}
 python Tools/enrich_landmarks.py
 if ($LASTEXITCODE -ne 0) {throw 'Landmark detail generation failed'}
 python -m unittest discover -s Tests -p 'test_*.py' -v
 if ($LASTEXITCODE -ne 0) {throw 'Expanded world validation failed'}
} finally {Pop-Location}
