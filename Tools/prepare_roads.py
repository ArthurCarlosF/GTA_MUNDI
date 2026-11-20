"""Stage a full-region road overlay without changing terrain, houses or spawn.

Surface fragments are clipped to the existing terrain triangles, so roads match
the actual collision floor rather than a separately sampled DEM. All uncertain
attributes and unmatched surveys are explicitly reported.
"""
import argparse
import hashlib
import json
import math
import shutil
import time
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
import numpy as np
from shapely import constrained_delaunay_triangles,intersection,make_valid,transform as vector_transform
from shapely.geometry import LineString,Polygon,box,Point,shape
from shapely.ops import transform,substring,unary_union
from shapely.strtree import STRtree
from prepare_world import Frame,parse_osm,key,STEP,N
from road_model import attributes,SurveyIndex,PROJECT,UNPROJECT
from disk_guard import check

RAW=ROOT/'Data/raw/roads';STAGE=RAW/'overlay'

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    check(len(payload)*2);temporary=path.with_suffix('.tmp');temporary.write_bytes(payload);temporary.replace(path)
    return hashlib.sha256(payload).hexdigest()

def normalize():
    features,_,_=parse_osm(ROOT/'Data/raw/industrial_barreiro.osm');survey=SurveyIndex()
    roads=[];parts=[];stats=Counter()
    bbox=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    region=transform(PROJECT.transform,box(*bbox))
    for feature in features:
        tags=feature['tags'];kind=tags.get('highway')
        if not kind or kind in ('proposed','construction','services','platform','corridor'):continue
        line=transform(PROJECT.transform,feature['geometry'])
        if line.length<.25 or not line.intersects(region):continue
        data=attributes(tags);record={'id':feature['id'],'name':tags.get('name',''),'highway':kind,
            'geometry':list(feature['geometry'].coords),'attributes':data,'parts':[]}
        derived=None
        if data['width_estimated'] and data['car_access'] and not tags.get('bridge') and not tags.get('tunnel'):
            derived=survey.surveyed_width(line)
        if derived:
            data.update(width_m=round(derived[0],3),width_source='derived from GeoContagem opposing curb geometries',
                        width_estimated=True,center_offset_m=round(derived[1],3))
            stats['width_derived_from_mapped_curbs']+=1
        elif data['width_estimated']:stats['width_without_survey']+=1
        else:stats['width_explicit_osm']+=1
        for k in ('lanes','maxspeed_kmh'):
            if data[k] is None:stats['missing_'+k]+=1
        if data['lane_markings']=='unknown':stats['missing_paint_confirmation']+=1
        steps=max(1,math.ceil(line.length/24))
        for j in range(steps):
            a=line.length*j/steps;b=line.length*(j+1)/steps;piece=substring(line,a,b)
            analyzed_length=piece.intersection(region).length
            if analyzed_length<.1:continue
            match=survey.match(piece,record['name']);surface=data['surface'];source=data['surface_source'];conflict=False
            if match:
                if surface=='unknown' or surface=='paved' and match['surface']!='paved':surface=match['surface'];source=match['provider']
                elif surface!=match['surface'] and surface not in ('unknown','paved') and match['surface']!='paved':conflict=True
            part={'from_m':round(a,3),'to_m':round(b,3),'surface':surface,'surface_source':source,
                  'survey':match,'conflict':conflict}
            record['parts'].append(part)
            stats['surface_'+surface+'_parts']+=1
            if source=='missing':stats['surface_missing_m']+=analyzed_length
            stats['road_length_m']+=analyzed_length
            if conflict:stats['surface_conflicts']+=1
            # Parallel curbs can correct a demonstrably offset centerline; retain provenance.
            offset=data.get('center_offset_m',0.)
            path=piece.offset_curve(offset,join_style='mitre') if offset else piece
            if path.is_empty or path.geom_type!='LineString':path=piece
            polygon=path.buffer(data['width_m']*.5,cap_style='round',join_style='round',quad_segs=3)
            parts.append({'geometry':polygon,'surface':surface,'road_id':record['id']})
        stats['roads']+=1;roads.append(record)
        if len(roads)%1500==0:print('Road attributes',len(roads),flush=True)
    # Areas mapped as medians are not carriageway, regardless of estimated road widths.
    medians=[transform(PROJECT.transform,shape(f['geometry'])) for f in json.loads((RAW/'cg_medians.geojson').read_text(encoding='utf-8'))['features'] if f.get('geometry')]
    write(RAW/'normalized_roads.json',{'roads':roads,'stats':dict(stats)})
    print('Road normalization',dict(stats),flush=True)
    return roads,parts,medians,stats

class Ground:
    def __init__(self,tile):
        self.frame=Frame(*tile['anchor']);self.vertices=np.asarray(tile['sections'][0]['vertices'])
        indices=np.asarray(tile['sections'][0]['indices']).reshape(-1,3);self.faces=self.vertices[indices]
        self.polygons=np.asarray([Polygon(t[:,:2]) for t in self.faces],dtype=object)
    def section(self,polygon,kind,lift=.025):
        if not polygon.is_valid:polygon=make_valid(polygon)
        vertices=[];indices=[]
        selected=np.asarray([i for i,p in enumerate(self.polygons) if p.intersects(polygon)],dtype=int)
        if not len(selected):return None
        fragments=intersection(self.polygons[selected],polygon)
        for face_index,fragment in zip(selected,fragments):
            face=self.faces[face_index];normal=np.cross(face[1]-face[0],face[2]-face[0])
            if abs(normal[2])<1e-8:continue
            for part in getattr(fragment,'geoms',[fragment]):
                if part.geom_type!='Polygon' or part.area<1e-5:continue
                for triangle in constrained_delaunay_triangles(part).geoms:
                    start=len(vertices)
                    for x,y in list(triangle.exterior.coords)[:3]:
                        z=face[0,2]-(normal[0]*(x-face[0,0])+normal[1]*(y-face[0,1]))/normal[2]+lift
                        vertices.append([round(float(x),5),round(float(y),5),round(float(z),5)])
                    a,b,c=vertices[-3:]
                    if abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))<=1e-8:
                        del vertices[-3:]
                        continue
                    # UE's ENU->ESU reflection is handled at runtime; keep source winding clockwise.
                    indices.extend([start,start+2,start+1] if triangle.exterior.is_ccw else [start,start+1,start+2])
        if not vertices:return None
        return {'kind':kind,'material':'/Game/Roads/Materials/M_Road_'+kind.title()+'.M_Road_'+kind.title(),
                'vertices':vertices,'indices':indices,'color':[255,255,255],'collision':False}

def prepare(resume=False):
    check(2*1024**3);roads,parts,medians,stats=normalize()
    world=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))
    source_manifest=json.loads((RAW/'manifest.json').read_text(encoding='utf-8'))
    polygons=[p['geometry'] for p in parts];tree=STRtree(polygons);median_tree=STRtree(medians)
    entries=[];total_vertices=0;start=time.monotonic();surface_areas=Counter()
    for tile_no,tile in enumerate(world['tiles']):
        original=json.loads((ROOT/'Data/generated'/tile['file']).read_bytes());ground=Ground(original)
        y,x=map(int,tile['id'].split('_'));geo_box=box(x*STEP,y*STEP,(x+1)*STEP,(y+1)*STEP)
        metric_box=transform(PROJECT.transform,geo_box)
        selected=tree.query(metric_box,predicate='intersects');groups=defaultdict(list);ids=set()
        for i in selected:
            p=parts[i];groups[p['surface']].append(p['geometry']);ids.add(p['road_id'])
        holes=[medians[i] for i in median_tree.query(metric_box,predicate='intersects')]
        hole=unary_union(holes) if holes else None
        path=STAGE/'road_tiles'/(tile['id']+'.json')
        cached=json.loads(path.read_bytes()) if resume and path.exists() else None
        if cached is not None and (cached['id']!=tile['id'] or cached['anchor']!=original['anchor']):raise ValueError('Resume tile differs from current world')
        sections=[]
        # Specific measured pavement takes precedence over generic/unknown at crossings.
        covered=None
        for kind in ('asphalt','concrete','pavers','cobble','gravel','dirt','unpaved','metal','wood','paved','unknown'):
            if kind not in groups:continue
            p=unary_union(groups[kind]).intersection(metric_box)
            if hole is not None:p=p.difference(hole)
            if covered is not None:p=p.difference(covered)
            if p.is_empty:continue
            covered=p if covered is None else covered.union(p)
            surface_areas[kind]+=p.area
            if cached is not None:continue
            def to_tile(x,y):
                lon,lat=UNPROJECT.transform(x,y);v=ground.frame.local(np.asarray(lat),np.asarray(lon),original['anchor'][2]);return v[:,0],v[:,1]
            local=vector_transform(p,to_tile,interleaved=False)
            section=ground.section(local,kind)
            if section:sections.append(section);total_vertices+=len(section['vertices'])
        road_tile=cached or {'id':tile['id'],'anchor':original['anchor'],'sections':sections,'road_ids':sorted(ids),
                   'ground_source':'existing compiled terrain triangles','height_lift_m':.025}
        if cached is not None:total_vertices+=sum(len(s['vertices']) for s in cached['sections'])
        sha=hashlib.sha256(path.read_bytes()).hexdigest() if cached is not None else write(path,road_tile)
        entries.append({'id':tile['id'],'file':'road_tiles/'+path.name,'sha256':sha,'sections':len(road_tile['sections']),'roads':len(ids)})
        if tile_no%20==0:print('Road tiles',tile_no+1,'/',len(world['tiles']),'vertices',total_vertices,flush=True)
    report={'version':1,'sources':source_manifest,'stats':dict(stats),'surface_area_m2':dict(surface_areas),
            'tiles':entries,'vertices':total_vertices,'elapsed_seconds':time.monotonic()-start,
            'fidelity_complete':False,'limitations':[
             'No lane paint is invented from lane count alone; missing paint observations remain pending.',
             'Road width defaults and curb-derived cross-sections are explicitly flagged, not certified measurements.',
             'Unknown surface types remain neutral; paved does not mean confirmed asphalt.',
             'This overlay follows existing 30 m DSM-derived terrain, not a surveyed road vertical profile.',
             'Bridges, tunnels, signals and autonomous vehicle traffic belong to later checklist items.',
             'Material textures represent pavement categories, not photographic scans of individual streets.']}
    write(STAGE/'roads.json',report);write(STAGE/'road_rules.json',{'version':1,'roads':roads})
    write(ROOT/'Artifacts/road_fidelity_report.json',report)
    print('Road overlay staged:',len(entries),'tiles;',total_vertices,'vertices',flush=True)
    return report

def install():
    report=json.loads((STAGE/'roads.json').read_bytes());check(2*1024**3)
    world_path=ROOT/'Data/generated/world.json';world=json.loads(world_path.read_text(encoding='utf-8'))
    if {t['id'] for t in report['tiles']}!={t['id'] for t in world['tiles']}:raise ValueError('Road overlay coverage does not match the world')
    backup=RAW/('before_roads_'+time.strftime('%Y%m%d-%H%M%S')+'.json');shutil.copy2(world_path,backup)
    for entry in report['tiles']:
        source=STAGE/entry['file']
        if hashlib.sha256(source.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Staged road tile checksum mismatch')
    for entry in report['tiles']:
        destination=ROOT/'Data/generated'/entry['file'];destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(STAGE/entry['file'],destination)
    for name in ('roads.json','road_rules.json'):shutil.copy2(STAGE/name,ROOT/'Data/generated'/name)
    by_id={x['id']:x for x in report['tiles']}
    for tile in world['tiles']:
        road=by_id[tile['id']];tile['road_file']=road['file'];tile['road_sha256']=road['sha256']
    world['roads']={'manifest':'roads.json','rules':'road_rules.json','version':1,'fidelity_complete':report['fidelity_complete']}
    write(world_path,world);print('Installed road overlay; terrain, buildings, NPC routes and exact spawn preserved.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--install',action='store_true');parser.add_argument('--install-only',action='store_true');parser.add_argument('--resume',action='store_true',help='Reuse completed staged tiles with unchanged inputs');args=parser.parse_args()
    if not args.install_only:prepare(args.resume)
    if args.install or args.install_only:install()
