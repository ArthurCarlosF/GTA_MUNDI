"""Cache the GeoContagem public building footprints for the playable region."""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from disk_guard import check

ROOT = Path(__file__).resolve().parents[1]
LAYER = (
    'https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/'
    'SIGM_BD_Publico/Parcelamento_Territorial_Publico/FeatureServer/6'
)
PAGE_SIZE = 1500


def cache_path(bbox):
    envelope = ','.join(map(str, bbox))
    cache_id = hashlib.sha256(envelope.encode()).hexdigest()[:12]
    return ROOT / 'Data/raw/municipal/contagem' / cache_id


def query(params, *, post=False):
    url = LAYER + '/query'
    encoded = urlencode(params)
    if not post:
        url += '?' + encoded
    body = encoded.encode() if post else None
    for attempt in range(4):
        try:
            with urlopen(url, body, timeout=90) as response:
                payload = response.read()
            data = json.loads(payload)
            if 'error' in data:
                raise RuntimeError(data['error'])
            return data, payload
        except (HTTPError, URLError, TimeoutError) as error:
            if attempt == 3 or (isinstance(error, HTTPError) and error.code < 500 and error.code != 429):
                raise
            time.sleep(2 ** attempt)


def save(path, payload):
    check(len(payload) * 2)
    temp = path.with_suffix('.tmp')
    temp.write_bytes(payload)
    temp.replace(path)


def fetch():
    check(1024**3)
    bbox = json.loads((ROOT / 'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    envelope = ','.join(map(str, bbox))
    cache = cache_path(bbox)
    cache.mkdir(parents=True, exist_ok=True)
    selection = {'where': '1=1', 'geometry': envelope, 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326}
    ids = sorted(query({**selection, 'returnIdsOnly': 'true', 'f': 'json'})[0]['objectIds'])
    count = len(ids)
    if not count or len(set(ids)) != count:
        raise RuntimeError('GeoContagem returned empty or duplicate IDs for the playable region')
    print(f'GeoContagem reports {count:,} building footprints in the region.', flush=True)

    def page(offset):
        path = cache / f'{offset:07d}.geojson'
        expected = ids[offset:offset + PAGE_SIZE]
        page_ids = []
        if path.is_file():
            payload = path.read_bytes()
            page_ids = [item['properties']['OBJECTID'] for item in json.loads(payload)['features']]
        if page_ids != expected:
            data, payload = query({
                'objectIds': ','.join(map(str, expected)), 'outSR': 4326, 'outFields': 'OBJECTID,ALTURA',
                'orderByFields': 'OBJECTID', 'f': 'geojson',
            }, post=True)
            page_ids = [item['properties']['OBJECTID'] for item in data['features']]
            if page_ids != expected:
                raise RuntimeError(f'GeoContagem returned IDs that differ from the regional index at {offset}')
            save(path, payload)
        return {'file': path.name, 'count': len(expected),
                'sha256': hashlib.sha256(payload).hexdigest()}

    pages = []
    offsets = range(0, count, PAGE_SIZE)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(page, offsets):
            pages.append(result)
            if len(pages) % 10 == 0:
                print(f'Downloaded {len(pages)}/{len(offsets)} pages.', flush=True)
    manifest = {'source': LAYER, 'bbox': bbox, 'crs': 'EPSG:4326', 'count': count, 'pages': pages}
    save(cache / 'manifest.json', json.dumps(manifest, indent=2).encode())
    print(f'Verified {count:,} distinct footprints in {cache.relative_to(ROOT)}.', flush=True)


if __name__ == '__main__':
    fetch()
