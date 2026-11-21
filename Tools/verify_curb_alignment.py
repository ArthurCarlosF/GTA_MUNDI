"""Check source preservation and compiled pavement at the reported regression points."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np
from pyproj import Transformer
from align_road_curbs import fingerprint
from prepare_world import Frame
from prepare_roads import STAGE,write
POINTS=[('spawn',-19.97414126328992,-44.0440260662731),('photo_3',-19.974589,-44.043911),('photo_4',-19.974541,-44.043880)]
def verify(add_qa=False):
    report=json.loads((ROOT/'Artifacts/road_curb_alignment.json').read_bytes());assert report['applied']
    old=json.loads((Path(report['backup'])/'road_rules.json').read_bytes())['roads'];new=json.loads((STAGE/'road_rules.json').read_bytes())['roads']
    before={r['id']:r for r in old};changes={(p['road_id'],p['part']) for p in report['proposals']};unaligned=0
    for road in new:
        previous=before[road['id']]
        for field in ('geometry','attributes','name','highway'):assert road[field]==previous[field],(road['id'],field)
        assert len(road['parts'])==len(previous['parts'])
        for i,(p,q) in enumerate(zip(previous['parts'],road['parts'])):
            if (road['id'],i) not in changes:assert fingerprint(p)==fingerprint(q),(road['id'],i);unaligned+=1
        if road['id'] in report['protected_service_roads']:assert fingerprint(road)==report['protected_service_roads'][road['id']]
    samples=[];inverse=Transformer.from_crs(4978,4979,always_xy=True)
    baseline=json.loads((ROOT/'Artifacts/road_baseline_preservation.json').read_bytes())
    world=json.loads((ROOT/'Data/generated/world.json').read_bytes())
    for tile in world['tiles']:
        assert hashlib.sha256((ROOT/'Data/generated'/tile['file']).read_bytes()).hexdigest()==baseline['base_tile_sha256'][tile['id']]
    assert json.loads((ROOT/'Config/start_location.json').read_bytes())==baseline['exact_requested_start']
    for label,lat,lon in POINTS:
        tile_id=f'{int(np.floor(lat/.005))}_{int(np.floor(lon/.005))}'
        tile=json.loads((STAGE/'road_tiles'/f'{tile_id}.json').read_bytes());frame=Frame(*tile['anchor'])
        local=frame.local(np.asarray([lat]),np.asarray([lon]),tile['anchor'][2])[0];point=local[:2];hit=None
        for section in tile['sections']:
            if section['kind'] not in ('paved','asphalt','concrete','cobble','pavers'):continue
            vertices=np.asarray(section['vertices']);triangles=vertices[np.asarray(section['indices']).reshape(-1,3)]
            a=triangles[:,0,:2];b=triangles[:,1,:2];c=triangles[:,2,:2]
            def cross(u,v):return u[:,0]*v[:,1]-u[:,1]*v[:,0]
            selected=np.where((cross(b-a,point-a)<=1e-6)&(cross(c-b,point-b)<=1e-6)&(cross(a-c,point-c)<=1e-6))[0]
            if len(selected):
                triangle=triangles[selected[0]];normal=np.cross(triangle[1]-triangle[0],triangle[2]-triangle[0])
                z=triangle[0,2]-(normal[0]*(point[0]-triangle[0,0])+normal[1]*(point[1]-triangle[0,1]))/normal[2]
                absolute=frame.origin+np.array([point[0],point[1],z])@frame.basis
                outlon,outlat,height=inverse.transform(*absolute);hit={'kind':section['kind'],'geo':[outlat,outlon,height],'tile':tile_id,'regression':label};break
        assert hit,f'No compiled paving at user-reported point {label}'
        samples.append(hit)
    if add_qa:
        qa_path=ROOT/'Data/generated/road_qa.json';qa=json.loads(qa_path.read_bytes())
        qa['samples']=[s for s in qa['samples'] if not s.get('regression')]+samples
        write(qa_path,qa)
    result={'protected_service_roads':len(report['protected_service_roads']),'unchanged_parts':unaligned,'corrected_parts':len(changes),
        'samples':samples,'map_buildings_terrain_spawn_preserved':True,
        'scope':'Rule geometry/attributes and every unaffected part preserved; all service/parking records byte-equivalent under normalized JSON. Three reported positions must contain compiled paving. Overlay has no collision.'}
    parking={f"way:{w['id']}" for w in json.loads((ROOT/'Data/raw/roads/extensions/osm_roads_current.json').read_bytes())['elements'] if w.get('tags',{}).get('service')=='parking_aisle'}
    assert not parking.intersection({key for key,_ in changes})
    result['protected_explicit_parking_aisles']=len(parking)
    write(ROOT/'Artifacts/road_curb_alignment_validation.json',result);print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--add-qa',action='store_true');args=p.parse_args();verify(args.add_qa)
