"""Remove only two superseded generated binaries, never source or other projects."""
from pathlib import Path
root=Path(__file__).resolve().parents[2]
scope=(root/'Intermediate').resolve()
build=(root/'Source/GTA_MUNDI/GTA_MUNDI.Build.cs').read_text()
if 'PrivatePCHHeaderFile = "Public/PlanetPCH.h"' not in build:raise RuntimeError('Private PCH not configured')
link=root/'Intermediate/Build/Win64/x64/UnrealEditor/Development/GTA_MUNDI/UnrealEditor-GTA_MUNDI.dll.rsp'
data=link.read_bytes();text=data.decode('utf-16') if data[:2] in (b'\xff\xfe',b'\xfe\xff') else data.decode('utf-8-sig')
if 'SharedPCH.UnrealEd.Project.ValApi' in text:raise RuntimeError('Old PCH still linked')
folder=scope/'Build/Win64/x64/GTA_MUNDIEditor/Development/UnrealEd'
freed=0
for name in ['SharedPCH.UnrealEd.Project.ValApi.Cpp20.h.pch','SharedPCH.UnrealEd.Project.ValApi.Cpp20.h.obj']:
    p=folder/name
    if not p.exists():continue
    if p.is_symlink() or not p.resolve().is_relative_to(scope):raise RuntimeError('Unsafe cache path')
    size=p.stat().st_size;p.unlink();freed+=size
print(f'Removed two obsolete project build binaries: {freed/1024**3:.2f} GiB')
