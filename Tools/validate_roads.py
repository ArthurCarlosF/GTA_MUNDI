"""Audit every road tile against its terrain and flag unresolved source fidelity."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
import numpy as np
from prepare_roads import STAGE,write

def validate(repair_winding=False):
    manifest=json.loads((STAGE/'roads.json').read_bytes())
    world=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))
    originals={t['id']:t for t in world['tiles']};counts=Counter()
    assert {t['id'] for t in manifest['tiles']}==set(originals),'Road tile coverage differs from world'
    for tile in manifest['tiles']:
        path=STAGE/tile['file'];data=json.loads(path.read_bytes())
        ground=json.loads((ROOT/'Data/generated'/originals[tile['id']]['file']).read_bytes())
        assert data['anchor']==ground['anchor'],'Road anchor changed'
        floor=np.asarray(ground['sections'][0]['vertices']);changed=False
        for section in data['sections']:
            vertices=np.asarray(section['vertices']);indices=np.asarray(section['indices'],dtype=int).reshape(-1,3)
            assert np.all(np.isfinite(vertices)) and np.all(indices>=0) and np.all(indices<len(vertices))
            assert vertices[:,2].min()>=floor[:,2].min()-.001 and vertices[:,2].max()<=floor[:,2].max()+.026,'Road not bounded by terrain'
            a,b,c=(vertices[indices[:,i]] for i in range(3))
            signed=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
            if repair_winding:
                keep=abs(signed)>1e-8;counts['degenerate_triangles_removed']+=int((~keep).sum())
                indices=indices[keep];signed=signed[keep]
                flip=signed>0;counts['triangles_reoriented']+=int(flip.sum())
                indices[flip]=indices[flip][:,[0,2,1]]
                if np.any(~keep) or np.any(flip):section['indices']=indices.ravel().tolist();changed=True
            else:assert np.all(signed<-1e-8),'Road triangle does not face sky or is degenerate'
            counts['triangles']+=len(indices);counts['vertices']+=len(vertices);counts['sections']+=1
            assert section.get('collision') is False,'Overlay must share the existing terrain collision'
        if changed:tile['sha256']=write(path,data)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==tile['sha256'],'Road tile checksum mismatch'
        counts['tiles']+=1
    if repair_winding:write(STAGE/'roads.json',manifest);write(ROOT/'Artifacts/road_fidelity_report.json',manifest)
    rules=json.loads((STAGE/'road_rules.json').read_bytes())
    assert len({r['id'] for r in rules['roads']})==len(rules['roads']),'Duplicate road IDs'
    for road in rules['roads']:
        attributes=road['attributes']
        assert attributes['direction'] in ('forward','reverse','both','unknown')
        assert .5<=attributes['width_m']<=40
        assert 'width_estimated' in attributes
        assert attributes['lane_markings'] in ('yes','no','unknown') or attributes['lane_markings']
        for part in road['parts']:
            assert part['to_m']>part['from_m']
            if part['surface_source']=='missing':assert part['surface']=='unknown'
            if part['survey'] and part['survey']['surface']=='paved' and attributes['surface']=='unknown':assert part['surface']=='paved' or part.get('photo_observation')
    report={'checks':dict(counts),'road_records':len(rules['roads']),'fidelity_complete':manifest['fidelity_complete'],
            'limitations':manifest['limitations']}
    write(ROOT/'Artifacts/road_validation.json',report)
    print(json.dumps(report,indent=2),flush=True)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repair-winding',action='store_true');a=p.parse_args();validate(a.repair_winding)
