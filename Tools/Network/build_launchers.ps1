$ErrorActionPreference='Stop'
. "$PSScriptRoot\..\Environment\project_environment.ps1"
$Root=$TaskProjectRoot
python "$Root\Tools\disk_guard.py"
if ($LASTEXITCODE -ne 0) {throw 'Reserva de espaco atingida'}
$Runtime=Join-Path $Root 'Dependencies\python'
$Builder=Join-Path $Root 'Dependencies\buildpython'
if (!(Test-Path -LiteralPath "$Builder\PyInstaller\__main__.py")) {
 python -m pip install --target $Builder 'pyinstaller==6.22.3' --disable-pip-version-check
 if ($LASTEXITCODE -ne 0) {throw 'Falha ao preparar PyInstaller local'}
}
$env:PYTHONPATH="$Builder;$Runtime"
$Dist=Join-Path $Root 'Build\NetworkTools'
$Work=Join-Path $Root 'Intermediate\NetworkTools'
New-Item -ItemType Directory -Path $Dist,$Work -Force | Out-Null
python -S -m PyInstaller --noconfirm --onefile --windowed --name GTA_MUNDI_Entrar --distpath $Dist --workpath "$Work\client" --specpath $Work "$PSScriptRoot\client_launcher.py"
if ($LASTEXITCODE -ne 0) {throw 'Falha ao montar o launcher'}
python -S -m PyInstaller --noconfirm --onefile --console --name GTA_MUNDI_Contas --paths $Runtime --exclude-module IPython --exclude-module numpy --exclude-module pandas --exclude-module pydantic --exclude-module scipy --exclude-module rasterio --exclude-module matplotlib --exclude-module torch --distpath $Dist --workpath "$Work\server" --specpath $Work "$PSScriptRoot\account_service.py"
if ($LASTEXITCODE -ne 0) {throw 'Falha ao montar o servico de contas'}
