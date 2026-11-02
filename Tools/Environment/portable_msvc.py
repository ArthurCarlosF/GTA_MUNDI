"""Recover a project-local MSVC toolchain from Microsoft's installed signed catalog.
Does not modify the installed Visual Studio or other projects. Payload hashes verified.
"""
import hashlib,json,sys,urllib.request,zipfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from disk_guard import check,ROOT
catalog=Path(r'C:\ProgramData\Microsoft\VisualStudio\Packages\_Instances\7a0aa06c\catalog.json')
packages=json.loads(catalog.read_text(encoding='utf-8-sig'))['packages']
ids={
 'Microsoft.VC.14.38.17.8.CRT.Headers.base',
 'Microsoft.VC.14.38.17.8.CRT.x64.Desktop.base',
 'Microsoft.VC.14.38.17.8.CRT.x64.OneCore.Desktop.base',
 'Microsoft.VC.14.38.17.8.CRT.x64.Store.base',
 'Microsoft.VC.14.38.17.8.Tools.HostX64.TargetX64.base',
 'Microsoft.VC.14.38.17.8.Tools.HostX64.TargetX64.Res.base',
}
selected=[p for p in packages if p['id'] in ids and p.get('language','en-US')=='en-US']
if set(p['id'] for p in selected)!=ids:raise RuntimeError('Required packages missing from catalog')
base=ROOT/'Dependencies'/'MSVC';downloads=base/'downloads';downloads.mkdir(parents=True,exist_ok=True)
check(sum(p.get('installSizes',{}).get('targetDrive',0)+sum(x['size'] for x in p['payloads']) for p in selected))
for p in selected:
 for payload in p['payloads']:
  out=downloads/payload['fileName']
  if not out.exists():
   print('Downloading',p['id'],flush=True)
   request=urllib.request.Request(payload['url'],headers={'User-Agent':'GTA-MUNDI-Development/0.1'})
   with urllib.request.urlopen(request,timeout=60) as response,out.open('wb') as target:
    while block:=response.read(1024*1024):check(len(block)*4);target.write(block)
  if hashlib.sha256(out.read_bytes()).hexdigest().lower()!=payload['sha256'].lower():raise RuntimeError('Hash mismatch: '+str(out))
  with zipfile.ZipFile(out) as z:
   for entry in z.infolist():
    if not entry.filename.startswith('Contents/'):continue
    rel=Path(entry.filename[len('Contents/'):]);dest=base/rel
    if not dest.resolve().is_relative_to(base.resolve()):raise RuntimeError('Unsafe archive path')
    if entry.is_dir():dest.mkdir(parents=True,exist_ok=True)
    elif not dest.exists():
     check(entry.file_size);dest.parent.mkdir(parents=True,exist_ok=True)
     with z.open(entry) as source,dest.open('wb') as target:shutil.copyfileobj(source,target)
  print('Verified and extracted',out.name,flush=True)
(base/'provenance.json').write_text(json.dumps(selected,indent=2),encoding='utf-8')
print('Project-local MSVC ready:',base)
