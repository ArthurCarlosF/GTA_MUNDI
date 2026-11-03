"""Stage GeoContagem footprints and heights before merging them into the map."""

import argparse
import hashlib
import json
from collections import defaultdict

import numpy as np
from pyproj import Geod
from shapely import transform, union_all
from shapely.geometry import Polygon, box, shape
from shapely.geometry.polygon import orient
from shapely.strtree import STRtree

from disk_guard import check
from fetch_contagem_buildings import LAYER, cache_path
from prepare_municipal_buildings import REGION, ROOT, STAGE as PBH_STAGE, install, section, write
from prepare_world import Frame, key, parse_osm

KIND = 'contagem_buildings'
HEIGHT_SOURCE = 'GeoContagem Edificação ALTURA'
STAGE = ROOT / 'Data/raw/municipal/contagem_overlay'
LICENSE = 'CC BY 4.0'
LICENSE_URL = 'https://creativecommons.org/licenses/by/4.0/'
CATALOG = 'https://contaspublicas.contagem.mg.gov.br/dadosAbertos'


def roof_footprints(mesh):
    vertices = mesh['vertices']
    triangles = mesh['indices']
    roof = []
    for offset in range(0, len(triangles), 3):
        a, b, c = (vertices[i] for i in triangles[offset:offset + 3])
        if a[2] == b[2] == c[2]:
            triangle = Polygon([a[:2], b[:2], c[:2]])
            if triangle.area > 0:
                roof.append(triangle)
        elif roof:
            # The preparer emits a building's flat roof before its walls.
            yield union_all(roof)
            roof = []
    if roof:
        yield union_all(roof)


def without_pbh_overlap(tile, buildings):
    pbh_tile = PBH_STAGE / (tile['id'] + '.json')
    if not pbh_tile.is_file():
        return buildings
    footprints = list(roof_footprints(json.loads(pbh_tile.read_bytes())))
    tree = STRtree(footprints)
    frame = Frame(*tile['anchor'])
    height = tile['anchor'][2]

    def to_enu(lon, lat):
        local = frame.local(lat, lon, height)
        return local[:, 0], local[:, 1]

    retained = []
    for entry in buildings:
        polygon = transform(entry[1], to_enu, interleaved=False)
        if any(polygon.intersection(footprints[i]).area >= .25 * min(polygon.area, footprints[i].area)
               for i in tree.query(polygon, predicate='intersects')):
            continue
        retained.append(entry)
    return retained


def prepare(world):
    check(2 * 1024**3)
    bounds = box(*world['bbox'])
    tiles = {item['id']: item for item in world['tiles']}
    cache = cache_path(world['bbox'])
    source = json.loads((cache / 'manifest.json').read_bytes())
    osm, _, _ = parse_osm(ROOT / 'Data/raw/industrial_barreiro.osm')
    existing = [entry['geometry'] for entry in osm if entry['tags'].get('building', 'no') != 'no']
    tree = STRtree(existing)
    geod = Geod(ellps='WGS84')
    groups = defaultdict(list)
    scanned = outside = unusable = overlap = 0

    for page in source['pages']:
        payload = (cache / page['file']).read_bytes()
        if hashlib.sha256(payload).hexdigest() != page['sha256']:
            raise ValueError(f'GeoContagem cached page differs from its manifest: {page["file"]}')
        for feature in json.loads(payload)['features']:
            scanned += 1
            props = feature['properties']
            height = props['ALTURA']
            if not feature['geometry'] or not isinstance(height, (float, int)) or not 1.5 <= height <= 160:
                unusable += 1
                continue
            geometry = shape(feature['geometry'])
            if not geometry.is_valid:
                geometry = geometry.buffer(0)
            for part, polygon in enumerate(getattr(geometry, 'geoms', [geometry])):
                if not isinstance(polygon, Polygon) or polygon.is_empty:
                    unusable += 1
                    continue
                center = polygon.representative_point()
                tile_id = '_'.join(map(str, key(center.y, center.x)))
                if tile_id not in tiles or not bounds.covers(center):
                    outside += 1
                    continue
                area = abs(geod.geometry_area_perimeter(orient(polygon))[0])
                if area < 6:
                    unusable += 1
                    continue
                if any(polygon.intersection(existing[i]).area >= .25 * min(polygon.area, existing[i].area)
                       for i in tree.query(polygon, predicate='intersects')):
                    overlap += 1
                    continue
                groups[tile_id].append((f'contagem:{props["OBJECTID"]}:{part}', polygon, height, area))

    if scanned != source['count'] or not groups:
        raise RuntimeError('GeoContagem extract is incomplete or has no usable buildings')
    entries = []
    heights = []
    pbh_overlap = 0
    for number, (tile_id, buildings) in enumerate(sorted(groups.items()), 1):
        tile = json.loads((REGION / tiles[tile_id]['file']).read_bytes())
        selected = without_pbh_overlap(tile, buildings)
        pbh_overlap += len(buildings) - len(selected)
        if not selected:
            continue
        heights.extend(entry[2] for entry in selected)
        mesh = section(tile, selected, KIND, HEIGHT_SOURCE)
        name = tile_id + '.json'
        size = write(STAGE / name, mesh)
        entries.append({'id': tile_id, 'file': name, 'count': len(selected), 'bytes': size})
        if number % 20 == 0:
            print(f'Staged {number}/{len(groups)} GeoContagem tiles', flush=True)
    audit = {
        'source': LAYER, 'provider': 'Prefeitura Municipal de Contagem', 'bbox': world['bbox'],
        'license': LICENSE, 'license_url': LICENSE_URL, 'catalog': CATALOG,
        'source_crs': source['crs'], 'rows_read': scanned, 'outside_region': outside,
        'overlap_with_osm_skipped': overlap, 'invalid_or_tiny_skipped': unusable,
        'overlap_with_pbh_skipped': pbh_overlap,
        'added_buildings': len(heights), 'height_percentiles_m': np.percentile(heights, [5, 50, 95]).round(2).tolist(),
        'appearance_estimated': True, 'tiles': entries,
    }
    write(STAGE / 'manifest.json', audit)
    print(f'Staged {len(heights):,} buildings across {len(entries)} GeoContagem tiles.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    world = json.loads((REGION / 'world.json').read_bytes())
    if args.install:
        staged = json.loads((STAGE / 'manifest.json').read_bytes())
        if world['bbox'] != staged['bbox']:
            raise ValueError('GeoContagem overlay was prepared for different geographic bounds')
        install(STAGE, KIND, 'contagem_fidelity')
    else:
        prepare(world)
