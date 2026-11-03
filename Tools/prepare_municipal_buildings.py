"""Fill missing building footprints with PBH's CC BY elevation-derived data.

The default operation stages an overlay without altering the playable map.
The --install operation merges it into the region's existing tile files.
"""
import argparse,csv,hashlib,json,math,os,re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from prepare_world import ROOT,Frame,N,STEP,key,parse_osm
from disk_guard import check
import numpy as np
from pyproj import Transformer
from shapely import constrained_delaunay_triangles,from_wkt
from shapely.geometry import Polygon,box
from shapely.geometry.polygon import orient
from shapely.errors import GEOSException
from shapely.ops import transform
from shapely.strtree import STRtree

SOURCE=ROOT/'Data/raw/municipal/20230502_edificacao.csv'
STAGE=ROOT/'Data/raw/municipal/overlay'
REGION=ROOT/'Data/generated'
DATASET='https://ckan.pbh.gov.br/dataset/edificacao_1/resource/fb07f4e1-6b08-49e4-bd26-ff83c4d7be67'
EXPECTED_MD5='a667b79a21806ad80ecbba286fadaf96'
FIRST_PAIR=re.compile(r'\(\s*([-+\d.eE]+)\s+([-+\d.eE]+)')

def digest(path,algorithm):
    with path.open('rb') as stream:return hashlib.file_digest(stream,algorithm).hexdigest()

def write(path,data):
    payload=json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8');check(len(payload)*2)
    path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_suffix(path.suffix+'.tmp');temporary.write_bytes(payload);os.replace(temporary,path)
    return len(payload)

def terrain_z(tile,lat,lon):
    iy,ix=map(int,tile['id'].split('_'));y=(lat/STEP-iy)*N;x=(lon/STEP-ix)*N
    y=min(N,max(0,y));x=min(N,max(0,x));i=min(N-1,int(y));j=min(N-1,int(x));u=x-j;v=y-i
    surface=tile['sections'][0]['vertices'];q=i*(N+1)+j
    return (1-v)*((1-u)*surface[q][2]+u*surface[q+1][2])+v*((1-u)*surface[q+N+1][2]+u*surface[q+N+2][2])

def section(tile,buildings,kind='pbh_buildings',height_source='PBH mean DSM minus mean DTM'):
    frame=Frame(*tile['anchor']);vertices=[];triangles=[];colors=[];height_samples=[]
    def append(points,color,index):
        start=len(vertices);vertices.extend(points);colors.extend([color]*len(points));triangles.extend(start+i for i in index)
    for identity,polygon,height,area in buildings:
        polygon=orient(polygon,sign=1.0);center=polygon.representative_point();roof_z=terrain_z(tile,center.y,center.x)+height
        seed=int(hashlib.sha256(identity.encode()).hexdigest()[:2],16)%18
        roof_color=[141+seed,104+seed,83+seed] if area<250 else [145+seed,143+seed,137+seed]
        wall_color=[162+seed,151+seed,132+seed]
        @lru_cache(maxsize=None)
        def position(lon,lat):
            point=frame.local(lat,lon,tile['anchor'][2])
            floor=min(terrain_z(tile,lat,lon)-.5,roof_z-.7)
            return round(float(point[0]),4),round(float(point[1]),4),round(floor,4)
        roof=round(roof_z,4)
        for triangle in constrained_delaunay_triangles(polygon).geoms:
            coords=list(triangle.exterior.coords)[:3];a,b,c=coords
            cross=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);order=[0,2,1] if cross>0 else [0,1,2]
            append([(*position(lon,lat)[:2],roof) for lon,lat in coords],roof_color,order)
        for ring in [polygon.exterior,*polygon.interiors]:
            coords=list(ring.coords)
            for (lo,la),(next_lo,next_la) in zip(coords,coords[1:]):
                if (lo,la)==(next_lo,next_la):continue
                start=position(lo,la);end=position(next_lo,next_la)
                append([start,end,(*start[:2],roof),(*end[:2],roof)],wall_color,[0,2,1,1,2,3])
        height_samples.append(round(height,2))
    return {'kind':kind,'color':[152,137,119],'vertex_colors':colors,'vertices':vertices,'indices':triangles,'feature_count':len(buildings),
            'height_min_m':min(height_samples),'height_max_m':max(height_samples),'height_source':height_source,'appearance_estimated':True}

def prepare(crs):
    check(900*1024**2)
    if digest(SOURCE,'md5')!=EXPECTED_MD5:raise ValueError('PBH archive hash differs from the published resource')
    manifest=json.loads((REGION/'world.json').read_text(encoding='utf-8'));tiles={t['id']:t for t in manifest['tiles']}
    west=min(t['anchor'][1] for t in tiles.values())-STEP*.5;east=max(t['anchor'][1] for t in tiles.values())+STEP*.5
    south=min(t['anchor'][0] for t in tiles.values())-STEP*.5;north=max(t['anchor'][0] for t in tiles.values())+STEP*.5
    to_geo=Transformer.from_crs(crs,4326,always_xy=True);to_utm=Transformer.from_crs(4326,crs,always_xy=True)
    bounds=box(west,south,east,north);projected=transform(to_utm.transform,bounds).buffer(850).bounds
    osm,_,_=parse_osm(ROOT/'Data/raw/industrial_barreiro.osm');existing=[x['geometry'] for x in osm if 'building' in x['tags'] and x['tags']['building']!='no'];tree=STRtree(existing)
    groups=defaultdict(list);scanned=inside=overlap=unusable=0;heights=[];csv.field_size_limit(4*1024**2)
    with SOURCE.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            scanned+=1;raw=row.get('GEOMETRIA','');pair=FIRST_PAIR.search(raw)
            if not pair:continue
            x,y=map(float,pair.groups())
            if not(projected[0]<=x<=projected[2] and projected[1]<=y<=projected[3]):continue
            try:
                height=float(row['MEDIA_MDE'])-float(row['MEDIA_MDT']);area=float(row['AREA']);geometry=transform(to_geo.transform,from_wkt(raw))
            except (ValueError,TypeError,GEOSException):continue
            if not geometry.is_valid:geometry=geometry.buffer(0)
            for i,poly in enumerate(getattr(geometry,'geoms',[geometry])):
                if not isinstance(poly,Polygon) or poly.is_empty:continue
                center=poly.representative_point()
                if not bounds.covers(center):continue
                inside+=1
                if not 1.5<=height<=160 or area<6:unusable+=1;continue
                if any(poly.intersection(existing[j]).area>=.25*min(poly.area,existing[j].area) for j in tree.query(poly,predicate='intersects')):overlap+=1;continue
                iy,ix=key(center.y,center.x);tile_id=f'{iy}_{ix}'
                if tile_id in tiles:groups[tile_id].append(('pbh:'+row['ID_EDIF']+':'+str(i),poly,height,area));heights.append(height)
    if not groups:raise ValueError('No matching PBH footprints; verify coordinate system')
    entries=[]
    for index,(tile_id,buildings) in enumerate(sorted(groups.items()),1):
        tile=json.loads((REGION/tiles[tile_id]['file']).read_text(encoding='utf-8'));mesh=section(tile,buildings);name=tile_id+'.json';size=write(STAGE/name,mesh)
        entries.append({'id':tile_id,'file':name,'count':len(buildings),'bytes':size})
        if index%20==0:print(f'Staged {index}/{len(groups)} municipal tiles',flush=True)
    audit={'source':DATASET,'license':'Creative Commons Attribution','source_crs':crs,'source_sha256':digest(SOURCE,'sha256'),'rows_read':scanned,'within_region':inside,'overlap_with_osm_skipped':overlap,
           'invalid_or_tiny_skipped':unusable,'added_buildings':sum(e['count'] for e in entries),'height_percentiles_m':[round(float(v),2) for v in np.percentile(heights,[5,50,95])],
           'scope':'Municipal PBH footprints and elevation-derived heights; facade appearance estimated; independent staged tile sections', 'tiles':entries}
    write(STAGE/'manifest.json',audit);print(json.dumps({k:v for k,v in audit.items() if k!='tiles'},ensure_ascii=False,indent=2),flush=True)

def install(stage=STAGE,kind='pbh_buildings',metadata_key='municipal_fidelity'):
    check(900*1024**2);audit=json.loads((stage/'manifest.json').read_text(encoding='utf-8'));path=REGION/'world.json';manifest=json.loads(path.read_text(encoding='utf-8'));tiles={t['id']:t for t in manifest['tiles']}
    for overlay in audit['tiles']:
        entry=tiles[overlay['id']];tile_path=REGION/entry['file'];tile=json.loads(tile_path.read_text(encoding='utf-8'));mesh=json.loads((stage/overlay['file']).read_text(encoding='utf-8'))
        if mesh['kind']!=kind:raise ValueError(f'Unexpected overlay kind in {overlay["file"]}')
        tile['sections']=[s for s in tile['sections'] if s['kind']!=kind];tile['sections'].append(mesh)
        entry['bytes']=write(tile_path,tile);entry['sha256']=digest(tile_path,'sha256')
    manifest[metadata_key]={k:v for k,v in audit.items() if k!='tiles'};write(path,manifest)
    print(f'Installed {audit["added_buildings"]} municipal buildings across {len(audit["tiles"])} tiles.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-crs',default='EPSG:31983');parser.add_argument('--install',action='store_true');args=parser.parse_args()
    install() if args.install else prepare(args.source_crs)
