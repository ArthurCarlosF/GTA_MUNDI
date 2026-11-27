"""Verify the cooked Windows distribution has the exact geodata required by runtime."""
import argparse,hashlib,json,shutil
from pathlib import Path
from disk_guard import ROOT,check

def verify(install_missing=False):
    source=ROOT/'Data/generated';pack=ROOT/'Build/Windows';project=pack/'GTA_MUNDI';destination=project/'Data/generated'
    for path in (pack/'GTA_MUNDI.exe',project/'Binaries/Win64/GTA_MUNDI.exe'):
        if not path.is_file():raise FileNotFoundError(path)
    manifest=json.loads((source/'world.json').read_text(encoding='utf-8'))
    tile_hashes={entry['file']:entry.get('sha256') for entry in manifest['tiles']}
    tile_hashes.update({entry['road_file']:entry.get('road_sha256') for entry in manifest['tiles'] if entry.get('road_file')})
    tile_hashes.update({entry['connection_file']:entry.get('connection_sha256') for entry in manifest['tiles'] if entry.get('connection_file')})
    entries=['world.json','npc_routes.json',*tile_hashes]
    if manifest.get('roads'):
        entries.extend([manifest['roads']['manifest'],manifest['roads']['rules'],'road_qa.json','road_observations.json'])
    if manifest.get('connections'):
        entries.extend([manifest['connections']['manifest'],'connection_qa.json'])
    copied=0
    def digest(path):
        with path.open('rb') as stream:
            return hashlib.file_digest(stream,'sha256').hexdigest()
    def ensure(original,staged,expected=None):
        nonlocal copied
        if not original.is_file():
            raise FileNotFoundError(original)
        original_hash=digest(original)
        if expected and original_hash!=expected:
            raise ValueError('Source tile differs from the map manifest: '+str(original))
        if staged.is_file() and staged.stat().st_size==original.stat().st_size and digest(staged)==original_hash:
            return
        if not install_missing:
            raise ValueError('Missing or stale staged file: '+str(staged))
        check(original.stat().st_size)
        staged.parent.mkdir(parents=True,exist_ok=True)
        temporary=staged.with_suffix(staged.suffix+'.tmp')
        shutil.copy2(original,temporary)
        if digest(temporary)!=original_hash:
            raise ValueError('Copied file differs from the source: '+str(temporary))
        temporary.replace(staged)
        copied+=1
    for name in entries:
        original=(source/name).resolve();staged=(destination/name).resolve()
        if not original.is_relative_to(source.resolve()) or not staged.is_relative_to(destination.resolve()):raise ValueError('Tile path escapes its directory')
        ensure(original,staged,tile_hashes.get(name))
    ensure(ROOT/'Config/start_location.json',project/'Config/start_location.json')
    for root in (pack,project):
        for directory in ('Saved/NetworkServer','Saved/Network'):
            state=root/directory
            if any((state/name).exists() for name in ('accounts.sqlite3','TLS/server.key','Tickets')):
                raise ValueError('Private server state found in the distribution: '+str(state))
    print(f'Windows distribution: {len(manifest["tiles"])} tiles, spawn and NPC routes verified; {copied} staged data files copied.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--install-missing',action='store_true');args=parser.parse_args();verify(args.install_missing)
