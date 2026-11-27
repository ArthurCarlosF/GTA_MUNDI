"""Independent mesh/preservation audit and native traversal test selection."""
import argparse,hashlib,json,math,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np
from shapely.geometry import LineString
from connection_model import UNPROJECT
from prepare_connections import RAW,STAGE,save

def validate(repair=False):
    manifest=json.loads((STAGE/'connections.json').read_bytes());world=json.loads((ROOT/'Data/generated/world.json').read_bytes())
    baseline=json.loads((RAW/'baseline/hashes.json').read_bytes());checks=Counter();repairs=0
    for tile in world['tiles']:
        for key,file in [('base',tile['file']),('roads',tile['road_file'])]:
            assert hashlib.sha256((ROOT/'Data/generated'/file).read_bytes()).hexdigest()==baseline[tile['id']][key],(tile['id'],key)
    assert (ROOT/'Config/start_location.json').read_bytes()==(RAW/'baseline/start_location.json').read_bytes()
    for t in manifest['tiles']:
        path=STAGE/t['file'];payload=path.read_bytes();assert hashlib.sha256(payload).hexdigest()==t['sha256']
        data=json.loads(payload);sections=data['sections']+data['road_sections']
        if data.get('terrain_replacement'):sections.append(data['terrain_replacement'])
        changed=False
        for s in sections:
            v=np.asarray(s['vertices']);ix=np.asarray(s['indices'],dtype=int)
            assert v.ndim==2 and v.shape[1]==3 and np.all(np.isfinite(v));assert len(ix)%3==0 and min(ix)>=0 and max(ix)<len(v)
            f=v[ix.reshape(-1,3)];area=np.linalg.norm(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]),axis=1)
            invalid=area<1e-9
            if invalid.any():
                if not repair:raise AssertionError((t['id'],s['kind'],'collapsed triangles',int(invalid.sum())))
                s['indices']=ix.reshape(-1,3)[~invalid].reshape(-1).tolist();repairs+=int(invalid.sum());changed=True
            checks['sections']+=1;checks['triangles']+=int((~invalid).sum());checks['vertices']+=len(v)
        if changed:
            save(path,data);t.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size)
        checks['tiles']+=1
    if repair:save(STAGE/'connections.json',manifest)
    profiles=json.loads((RAW/'profiles.json').read_bytes())['profiles'];samples=[]
    for kind in ('bridge','stairs','tunnel','approach'):
        candidates=[p for p in profiles if p['kind']==kind and p['distance'][-1]>=10 and p['record']['attributes']['access_raw'] not in ('private','no')
            and p['record']['tags'].get('foot')!='no' and p['record']['attributes']['width_m']>=1.5 and p['max_grade']<.55]
        if kind=='bridge':candidates=[p for p in candidates if min(np.array(p['height'])-np.array(p['base']))>-.03]
        assert candidates,'No public traversable QA candidate for '+kind
        candidates.sort(key=lambda p:(not p['record']['municipal_matches'],abs(p['distance'][-1]-35)))
        for p in candidates[:2]:
            line=LineString(p['geometry']);length=line.length
            distances=np.unique(np.r_[np.linspace(.1,length-.1,max(9,math.ceil(length/.7)+1)),
                [d for d in p['distance'] if .1<d<length-.1]]);route=[]
            for d in distances:
                point=line.interpolate(float(d));h=float(np.interp(d,p['distance'],p['height']))
                if kind=='stairs':
                    from connection_mesh import stair_schedule
                    _,floor,_=stair_schedule(line,p['height'][0],p['height'][-1],p['record']['attributes']['width_m'],p['record']['tags']);h=floor(float(d))
                lon,lat=UNPROJECT.transform(point.x,point.y);route.append([lat,lon,h+.025])
            sample={'id':p['id'],'kind':kind,'geo':route[len(route)//2],'route':route,'clearance_m':p.get('clearance_m',0),
                'vertical_estimated':True,'municipal_matches':p['record']['municipal_matches'],
                'length_m':length,'reverse_allowed':p['record']['tags'].get('oneway:foot') not in ('yes','1','true')}
            samples.append(sample)
    vehicle_samples=[]
    for kind in ('bridge','tunnel'):
        candidates=[p for p in profiles if p['kind']==kind and p['record']['attributes']['car_access']
            and p['record']['attributes']['access_raw'] not in ('no','private') and p['record']['attributes']['width_m']>=4
            and 25<p['distance'][-1]<200 and p['max_grade']<.15]
        candidates.sort(key=lambda p:(not p['record']['municipal_matches'],abs(p['distance'][-1]-60)))
        assert candidates,'No car QA candidate for '+kind
        p=candidates[0];line=LineString(p['geometry']);route=[]
        for d in np.linspace(3,line.length-3,max(8,math.ceil(line.length/2))):
            q=line.interpolate(float(d));lon,lat=UNPROJECT.transform(q.x,q.y)
            route.append([lat,lon,float(np.interp(d,p['distance'],p['height']))+.025])
        direction=p['record']['attributes']['direction']
        if direction=='reverse':route.reverse()
        vehicle_samples.append({'id':p['id'],'kind':kind,'route':route,'reverse_allowed':direction=='both','length_m':line.length})
    save(STAGE/'connection_qa.json',{'samples':samples,'vehicle_samples':vehicle_samples,
        'scope':'Native floors/headroom and full mapped sample traversal in both allowed directions; two public walking samples per category and car bridge/tunnel samples, not a citywide traversal certificate'})
    report={'checks':dict(checks),'collapsed_triangles_repaired':repairs,'preserved_base_tiles':504,'preserved_road_tiles':504,
        'exact_spawn_preserved':True,'qa_samples':len(samples),'pending_profiles':manifest['pending'],
        'scope':'Offline topology and original-byte preservation only. Native passage/traversal and visual/source review still required.',
        'fidelity_complete':False,'native_validated':False,
        'staged_manifest_sha256':hashlib.sha256((STAGE/'connections.json').read_bytes()).hexdigest()}
    save(ROOT/'Artifacts/connection_geometry_validation.json',report);print(json.dumps({k:v for k,v in report.items() if k!='pending_profiles'}),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repair',action='store_true');args=p.parse_args();validate(args.repair)
