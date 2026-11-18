"""Fetch only the MIT-licensed human and three compatible motion clips.

Pin the upstream tree, verify Git blob hashes, preserve the storage reserve.
"""
import concurrent.futures
import hashlib
import json
import urllib.request
from pathlib import Path
from disk_guard import ROOT, check

DEST = ROOT / 'Data/raw/characters/rocketbox'
SOURCE = 'https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox'


def fetch():
    pinned = json.loads((ROOT/'Data/references/protagonist_sources.json').read_text(encoding='utf-8'))
    entries = pinned['files']
    check(sum(item['size'] for item in entries))
    DEST.mkdir(parents=True, exist_ok=True)

    def one(item):
        target = DEST/item['local']
        target.parent.mkdir(parents=True, exist_ok=True)
        def valid():
            if not target.exists():
                return False
            data = target.read_bytes()
            return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest() == item['sha']
        if not valid():
            temporary = target.with_suffix(target.suffix+'.download')
            urllib.request.urlretrieve(f"{SOURCE}/{pinned['tree']}/{item['path']}", temporary)
            temporary.replace(target)
        if not valid():
            raise ValueError('Upstream blob mismatch: '+str(target))
        item['sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
        print('Verified', item['local'], flush=True)
        return item

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        entries = list(pool.map(one, entries))
    manifest = {'provider': 'Microsoft Rocketbox', 'repository': SOURCE.replace('raw.githubusercontent.com','github.com'),
                'tree': pinned['tree'], 'license': 'MIT; Copyright (c) 2020 Microsoft', 'files': entries}
    (DEST/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


if __name__ == '__main__':
    fetch()
