"""Stage connection profiles/meshes independently from the approved city layers."""
import argparse,hashlib,json,math,shutil,sys,time
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np
from shapely.geometry import LineString,Polygon,box,shape
from shapely.ops import transform,substring,unary_union
from shapely.strtree import STRtree
from connection_model import build_profiles,PROJECT,UNPROJECT
from connection_mesh import corridor
from prepare_world import Frame
from prepare_roads import Ground
from fetch_connection_sources import RAW,save
from disk_guard import check
STAGE=RAW/'overlay'

def profiles():
    world=json.loads((ROOT/'Data/generated/world.json').read_bytes());inventory=json.loads((RAW/'inventory.json').read_bytes())
    baseline=RAW/'baseline'
    if not baseline.exists():
        baseline.mkdir()
        for file in ('world.json','roads.json','road_rules.json','road_qa.json','npc_routes.json'):shutil.copy2(ROOT/'Data/generated'/file,baseline/file)
        shutil.copy2(ROOT/'Config/start_location.json',baseline/'start_location.json')
        save(baseline/'hashes.json',{t['id']:{'base':hashlib.sha256((ROOT/'Data/generated'/t['file']).read_bytes()).hexdigest(),'roads':t['road_sha256']} for t in world['tiles']})
    start=time.monotonic();ps,pending,_=build_profiles(inventory,world);result=[];trimmed=[]
    for p in ps.values():
        p['source_way_id']=p['record'].get('source_way_id',p['id'])
        if p['kind']!='approach':trimmed.append(p);continue
        delta=abs(p['height']-p['base']);indices=np.where(delta>.025)[0]
        if not len(indices):continue
        groups=np.split(indices,np.where(np.diff(indices)>1)[0]+1)
        for part,group in enumerate(groups):
            lo=max(0,int(group[0])-1);hi=min(len(delta)-1,int(group[-1])+1)
            start_at=float(p['distance'][lo]);end_at=float(p['distance'][hi])
            if end_at-start_at<.2:continue
            q={**p,'id':p['id']+'/approach:'+str(part),'line':substring(p['line'],start_at,end_at),
                'source_interval_m':[start_at,end_at]}
            for name in ('distance','xy','height','base'):q[name]=p[name][lo:hi+1].copy()
            q['distance']-=start_at;trimmed.append(q)
    from connection_widths import constrain_parallel_flights
    print('Parallel pedestrian width bounds',constrain_parallel_flights(trimmed),flush=True)
    for p in trimmed:
        q={k:v for k,v in p.items() if k not in ('line','distance','xy','height','base')}
        q.update(geometry=list(p['line'].coords),**{k:p[k].tolist() for k in ('distance','xy','height','base')})
        q['max_grade']=float(max(abs(np.diff(p['height'])/np.diff(p['distance']))));result.append(q)
    save(RAW/'profiles.json',{'profiles':result,'pending':pending,'elapsed_seconds':time.monotonic()-start})
    print('Profiles',len(result),dict(Counter(p['kind'] for p in result)),'pending',len(pending),'seconds',time.monotonic()-start,flush=True)

def clip_triangle(points,bounds):
    """Sutherland-Hodgman in XY retaining interpolated height, even on walls."""
    output=[np.asarray(p,float) for p in points];ring=list(bounds.exterior.coords)
    if not bounds.exterior.is_ccw:ring=ring[::-1]
    for a,b in zip(ring,ring[1:]):
        previous=output;output=[]
        if not previous:break
        def side(p):return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
        for u,v in zip(previous,[*previous[1:],previous[0]]):
            su,sv=side(u),side(v)
            if su>=-1e-7:output.append(u)
            if (su>=0)!=(sv>=0):output.append(u+(v-u)*(su/(su-sv)))
    return [np.asarray((output[0],output[j],output[j+1])) for j in range(1,len(output)-1)
        if np.linalg.norm(np.cross(output[j]-output[0],output[j+1]-output[0]))>1e-8]

def section_from_global(mesh,bounds,frame,kind,material=None,color=(150,145,135)):
    if not mesh.indices:return None
    points=np.asarray(mesh.vertices);triangles=points[np.asarray(mesh.indices).reshape(-1,3)];clipped=[]
    for face in triangles:clipped.extend(clip_triangle(face,bounds))
    if not clipped:return None
    v=np.asarray(clipped).reshape(-1,3);lon,lat=UNPROJECT.transform(v[:,0],v[:,1]);local=frame.local(lat,lon,v[:,2])
    result={'kind':kind,'color':list(color),'vertices':np.round(local,5).tolist(),'indices':list(range(len(v)))}
    if material:result['material']=material
    return result

def local_polygon(polygon,frame):
    def convert(x,y,z=None):
        lon,lat=UNPROJECT.transform(x,y);p=frame.local(np.asarray(lat),np.asarray(lon),frame_height(frame));return p[:,0],p[:,1]
    result=transform(convert,polygon)
    if not result.is_valid:
        from shapely import make_valid
        result=make_valid(result)
        result=unary_union([p for p in getattr(result,'geoms',[result]) if p.geom_type in ('Polygon','MultiPolygon')])
    return result
def frame_height(frame):return float(__import__('connection_model').ECEF_TO_GEO.transform(*frame.origin)[2])

def subtract_section(section,mask,keep_inside=False):
    """Keep untouched triangles; split only the ones intersecting the corridor."""
    from shapely import constrained_delaunay_triangles
    vertices=np.asarray(section['vertices']);faces=vertices[np.asarray(section['indices']).reshape(-1,3)]
    out=[]
    for f in faces:
        poly=Polygon(f[:,:2])
        if not poly.intersects(mask):
            if not keep_inside:out.extend(f)
            continue
        normal=np.cross(f[1]-f[0],f[2]-f[0])
        if abs(normal[2])<1e-10:continue
        difference=poly.intersection(mask) if keep_inside else poly.difference(mask)
        for p in getattr(difference,'geoms',[difference]):
            if p.geom_type!='Polygon' or p.area<1e-7:continue
            for triangle in constrained_delaunay_triangles(p).geoms:
                xy=np.asarray(list(triangle.exterior.coords)[:3]);z=f[0,2]-(normal[0]*(xy[:,0]-f[0,0])+normal[1]*(xy[:,1]-f[0,1]))/normal[2]
                v=np.column_stack((xy,z))
                if np.cross(v[1]-v[0],v[2]-v[0])[2]>0:v=v[::-1]
                out.extend(v)
    return {**section,'vertices':np.round(out,5).tolist(),'indices':list(range(len(out)))} if out else None

def generate():
    check(2*1024**3);STAGE.mkdir(exist_ok=True)
    world=json.loads((ROOT/'Data/generated/world.json').read_bytes());payload=json.loads((RAW/'profiles.json').read_bytes())
    from connection_approaches import groups,boundary_body,densify,shifted as shift_mesh
    from connection_model import Terrain
    from connection_mesh import Mesh
    ps=payload['profiles'];geometry=[];physical=[]
    rules=json.loads((ROOT/'Data/generated/road_rules.json').read_bytes())['roads']
    for p in ps:p['line']=LineString(p['geometry'])
    car_groups=groups(ps,rules);terrain=Terrain(world)
    for group in car_groups:group['body']=boundary_body(group,terrain)
    for p in ps:
        if 'approved_approach_outline' in p:
            polygon=p['approved_approach_outline'];negative=min(np.asarray(p['height'])-p['base'])<-.02
            m={'floor':Mesh(),'body':Mesh(),'rails':Mesh(),'footprint':polygon,'hole':polygon if negative else Polygon(),
                'width_m':p['record']['attributes']['width_m'],'material':None}
        else:m=corridor(p)
        geometry.append(m['footprint']);physical.append(m)
    tree=STRtree(geometry);all_masks=unary_union(geometry)
    changed={p.get('source_way_id',p['id']) for p in ps}
    road_lines=[transform(PROJECT.transform,LineString(r['geometry'])) for r in rules];road_tree=STRtree(road_lines)
    entries=[];qa=[];total=Counter()
    for ordinal,t in enumerate(world['tiles']):
        y,x=map(int,t['id'].split('_'));bounds=transform(PROJECT.transform,box(x*.005,y*.005,(x+1)*.005,(y+1)*.005))
        ids=list(tree.query(bounds,predicate='intersects'))
        if not ids:continue
        tile=json.loads((ROOT/'Data/generated'/t['file']).read_bytes());frame=Frame(*tile['anchor'])
        holes=unary_union([physical[i]['hole'] for i in ids]).intersection(bounds);mask=unary_union([geometry[i] for i in ids]).intersection(bounds)
        local_mask=local_polygon(mask,frame);sections=[];ground=Ground(tile)
        local_groups=[]
        for group in car_groups:
            clipped=group['polygon'].intersection(bounds)
            if clipped.is_empty or clipped.area<.01:continue
            local=local_polygon(clipped,frame);local_groups.append((group,local))
            floor=ground.section(local,'paved',lift=0)
            if floor:
                floor=shift_mesh(densify(floor),frame,group);floor.pop('material',None)
                floor.update(kind='approach_floor',color=tile['sections'][0]['color']);sections.append(floor)
            body=section_from_global(group['body'],bounds,frame,'approach_body')
            if body:sections.append(body)
        for i in ids:
            p=ps[i];m=physical[i]
            for name,color in (('floor',(255,255,255)),('body',(149,145,136)),('rails',(155,155,150))):
                if name=='rails':color=m.get('rails_color',color)
                s=section_from_global(m[name],bounds,frame,p['kind']+'_'+name,m['material'] if name=='floor' else None,color)
                if s:sections.append(s);total['vertices']+=len(s['vertices'])
            mid=len(p['distance'])//2;lon,lat=UNPROJECT.transform(*p['xy'][mid]);h=p['height'][mid]
            if bounds.covers(__import__('shapely').geometry.Point(p['xy'][mid])):qa.append({'id':p['id'],'kind':p['kind'],'geo':[lat,lon,h+.025],'width_m':m['width_m'],'record':p['record']})
        road_data=json.loads((ROOT/'Data/generated'/t['road_file']).read_bytes());replacements=[]
        for s in road_data['sections']:
            replaced=subtract_section(s,local_mask)
            if replaced:replacements.append(replaced)
            # Copy the existing approved visible pavement/paint/kerbs, changing
            # height only. Do not reconstruct their horizontal layout from OSM.
            for group,local in local_groups:
                inner=subtract_section(s,local,keep_inside=True)
                if inner:replacements.append(shift_mesh(densify(inner),frame,group))
            if s['kind'] in ('paint_white','paint_yellow','curb','sidewalk'):
                special=unary_union([geometry[i] for i in ids if ps[i]['kind']!='approach']).intersection(bounds)
                static=local_polygon(special,frame).difference(unary_union([g[1] for g in local_groups]))
                if not static.is_empty:
                    inner=subtract_section(s,static,keep_inside=True)
                    if inner:replacements.append(inner)
        # Restore genuinely mapped lower/upper ordinary roads after removing the
        # old projected bridge/tunnel strip from the merged pavement sections.
        restorations=defaultdict(list)
        for j in road_tree.query(mask,predicate='dwithin',distance=30):
            r=rules[j]
            if r['id'] in changed:continue
            line=road_lines[j]
            for part in r['parts']:
                piece=substring(line,part['from_m'],min(line.length,part['to_m']))
                if piece.distance(mask)>part['width_m']/2+.1:continue
                a=part.get('curb_alignment')
                if a:polygon=shape(a['polygon'])
                else:
                    offset=part.get('center_offset_m',0)
                    if offset:
                        shifted=piece.offset_curve(offset)
                        if shifted.geom_type=='LineString' and not shifted.is_empty:piece=shifted
                    polygon=piece.buffer(part['width_m']/2,quad_segs=3)
                polygon=polygon.intersection(mask)
                if polygon.is_empty:continue
                kind='sidewalk' if r['attributes'].get('footway')=='sidewalk' else part['surface']
                restorations[kind].append(local_polygon(polygon,frame))
        for kind,parts in restorations.items():
            polygon=unary_union(parts).difference(unary_union([g[1] for g in local_groups]))
            s=ground.section(polygon,kind)
            if s:replacements.append(s)
        result={'id':t['id'],'anchor':t['anchor'],'sections':sections,'road_sections':replacements,'connection_ids':[ps[i]['id'] for i in ids]}
        if not holes.is_empty:
            result['terrain_replacement']=subtract_section(tile['sections'][0],local_polygon(holes,frame))
            assert result['terrain_replacement'],'Connection void removed the entire terrain tile'
        file='connection_tiles/'+t['id']+'.json';path=STAGE/file;save(path,result)
        entries.append({'id':t['id'],'file':file,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size})
        print('Connection tile',ordinal+1,'/',len(world['tiles']),t['id'],len(ids),flush=True)
    report={'version':1,'bbox':world['bbox'],'tiles':entries,'profiles':dict(Counter(p['kind'] for p in ps)),
        'pending':payload['pending'],'stats':dict(total),'fidelity_complete':False,
        'source_inventory':'Data/raw/connections/sources.json','estimated_vertical_geometry':True,
        'baseline':'Data/raw/connections/baseline','qa':qa,
        'input_fingerprints':{str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in
            (RAW/'profiles.json',ROOT/'Data/generated/road_rules.json',ROOT/'Tools/connection_mesh.py',ROOT/'Tools/prepare_connections.py')},
        'limitations':['Municipal footprints and OSM layers are not measured deck/floor elevations.',
            'Clearances, parapets, slab thicknesses and approach grades are engineering estimates, not exact replicas.',
            'Mixed municipal stair/ramp/footbridge features require classification before adding unmapped connections.']}
    save(STAGE/'connections.json',report);print('Staged connection tiles',len(entries),dict(total),flush=True)

def install():
    check(2*1024**3)
    validation=json.loads((ROOT/'Artifacts/connection_geometry_validation.json').read_bytes())
    payload=(STAGE/'connections.json').read_bytes()
    if hashlib.sha256(payload).hexdigest()!=validation['staged_manifest_sha256']:raise ValueError('Connection geometry was not audited after the last generation')
    manifest=json.loads(payload);world_path=ROOT/'Data/generated/world.json';world=json.loads(world_path.read_bytes())
    if manifest['bbox']!=world['bbox']:raise ValueError('Physical connections have different coverage')
    baseline=json.loads((RAW/'baseline/hashes.json').read_bytes())
    for t in world['tiles']:
        if hashlib.sha256((ROOT/'Data/generated'/t['file']).read_bytes()).hexdigest()!=baseline[t['id']]['base']:raise ValueError('Base changed since structure planning')
        if hashlib.sha256((ROOT/'Data/generated'/t['road_file']).read_bytes()).hexdigest()!=baseline[t['id']]['roads']:raise ValueError('Roads changed since structure planning')
    if (ROOT/'Config/start_location.json').read_bytes()!=(RAW/'baseline/start_location.json').read_bytes():raise ValueError('Start location changed')
    for t in manifest['tiles']:
        source=(STAGE/t['file']).resolve();target=(ROOT/'Data/generated'/t['file']).resolve()
        if not source.is_relative_to(STAGE.resolve()) or not target.is_relative_to((ROOT/'Data/generated').resolve()):raise ValueError('Unsafe connection path')
        if hashlib.sha256(source.read_bytes()).hexdigest()!=t['sha256']:raise ValueError('Staged connection hash mismatch')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    for name in ('connections.json','connection_qa.json'):shutil.copy2(STAGE/name,ROOT/'Data/generated'/name)
    by_id={t['id']:t for t in manifest['tiles']}
    for t in world['tiles']:
        if t['id'] in by_id:t.update(connection_file=by_id[t['id']]['file'],connection_sha256=by_id[t['id']]['sha256'])
        else:t.pop('connection_file',None);t.pop('connection_sha256',None)
    world['connections']={'manifest':'connections.json','version':1,'development_in_progress':True,'fidelity_complete':False}
    save(world_path,world);print('Installed development connection layer; base/roads/spawn bytes preserved, native validation still required',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--profiles-only',action='store_true');p.add_argument('--generate',action='store_true');p.add_argument('--install',action='store_true');args=p.parse_args()
    if args.profiles_only:profiles()
    elif args.generate:generate()
    elif args.install:install()
    else:p.error('Select --profiles-only, --generate or --install')
