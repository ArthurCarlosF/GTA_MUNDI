"""Propose/apply bounded road alignment repairs, preserving all service/parking roads."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
from shapely.geometry import LineString,box,shape,MultiPoint
from shapely import transform as vector_transform
from shapely.strtree import STRtree
from shapely.ops import transform,substring
import numpy as np
from road_extensions import ExtensionIndex
from curb_alignment import CurbCorridorIndex,ClosedCurbBlocks,eligible
from road_model import PROJECT,UNPROJECT
from prepare_world import Frame
from disk_guard import check
from prepare_roads import STAGE,RAW,write
def fingerprint(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()
def filter_safe(proposals,index):
    polygons=[shape(p['alignment']['polygon']) for p in proposals];rejected={}
    medians=index.medians+[transform(PROJECT.transform,shape(f['geometry'])) for f in json.loads((RAW/'cg_medians.geojson').read_bytes())['features'] if f.get('geometry')]
    median_tree=STRtree(medians)
    for i,polygon in enumerate(polygons):
        if any(polygon.intersection(medians[j]).area>.25 for j in median_tree.query(polygon,predicate='intersects')):rejected[i]='Mapped median intersects recovered corridor'
    tree=STRtree(polygons)
    for tile in json.loads((ROOT/'Data/generated/world.json').read_bytes())['tiles']:
        y,x=map(int,tile['id'].split('_'));bounds=transform(PROJECT.transform,box(x*.005,y*.005,(x+1)*.005,(y+1)*.005))
        candidates=[int(i) for i in tree.query(bounds,predicate='intersects') if i not in rejected]
        if not candidates:continue
        data=json.loads((ROOT/'Data/generated'/tile['file']).read_bytes());frame=Frame(*data['anchor'])
        footprints=[MultiPoint([(v[0],v[1]) for v in b['vertices']]).convex_hull for b in data['buildings']]
        building_tree=STRtree(footprints)
        def local(x,y):
            lon,lat=UNPROJECT.transform(x,y);v=frame.local(np.asarray(lat),np.asarray(lon),data['anchor'][2]);return v[:,0],v[:,1]
        for i in candidates:
            polygon=vector_transform(polygons[i],local,interleaved=False)
            if any(polygon.intersection(footprints[j]).area>1 for j in building_tree.query(polygon,predicate='intersects')):
                rejected[i]='Recovered corridor overlaps an existing building footprint by more than 1m2'
    return [p for i,p in enumerate(proposals) if i not in rejected],[{'road_id':proposals[i]['road_id'],'part':proposals[i]['part'],'reason':reason} for i,reason in rejected.items()]
def propose(apply=False):
    check(512*1024**2)
    index=ExtensionIndex();corridors=CurbCorridorIndex(index.curbs,index.curb_sources)
    blocks=ClosedCurbBlocks(index.curbs,index.curb_sources)
    rules=json.loads((STAGE/'road_rules.json').read_bytes());proposals=[];protected={};before={};areas=[]
    already_aligned=any(p.get('curb_alignment') for r in rules['roads'] for p in r['parts'])
    if apply and already_aligned:raise ValueError('Alignment already applied. Resume prepare_roads.py --from-rules --resume; preserve the existing alignment audit/backup.')
    for road in rules['roads']:
        if road['highway']=='service':protected[road['id']]=fingerprint(road)
        before[road['id']]=fingerprint(road);line=transform(PROJECT.transform,LineString(road['geometry']))
        for i,part in enumerate(road['parts']):
            if not eligible(road,part):continue
            path=substring(line,part['from_m'],min(line.length,part['to_m']));offset=part.get('center_offset_m',0)
            if offset:
                moved=path.offset_curve(offset,join_style='mitre')
                if moved.is_empty or moved.geom_type!='LineString':continue
                path=moved
            m=corridors.propose(path,part['width_m']) or blocks.propose(path,part['width_m'])
            if not m:continue
            proposals.append({'road_id':road['id'],'name':road['name'],'part':i,'from_m':part['from_m'],'to_m':part['to_m'],
                'old_width_m':part['width_m'],'old_offset_m':offset,'previous_centerline':list(path.coords),'alignment':m})
    proposals,rejected=filter_safe(proposals,index);changed={p['road_id'] for p in proposals}
    unchanged={key:value for key,value in before.items() if key not in changed}
    by_id={r['id']:r for r in rules['roads']}
    for p in proposals:
        m=p['alignment'];part=by_id[p['road_id']]['parts'][p['part']]
        areas.append(shape(m['polygon']).union(LineString(p['previous_centerline']).buffer(p['old_width_m']*.5)).buffer(30))
        if apply:
            part['alignment_before']={k:part[k] for k in ('width_m','center_offset_m','surface','surface_source')}
            part['curb_alignment']=m;part['width_m']=m['width_m'];part['center_offset_m']=p['old_offset_m']+m['offset_from_previous_m']
    report={'applied':apply,'proposals':proposals,'repaired_parts':len(proposals),'protected_service_roads':protected,
        'unchanged_roads':unchanged,'rejected_proposals':rejected,'scope':'Only public non-bridge streets with no accepted local profile and demonstrated misplaced or incomplete paving relative to mapped kerbs. All service/parking roads untouched.'}
    if apply:
        backup=RAW/('before_curb_alignment_'+time.strftime('%Y%m%d-%H%M%S'));backup.mkdir()
        assert backup.resolve().is_relative_to(RAW.resolve())
        for name in ('road_rules.json','roads.json'):(backup/name).write_bytes((STAGE/name).read_bytes())
        write(STAGE/'road_rules.json',rules);manifest=json.loads((STAGE/'roads.json').read_bytes());dirty=[]
        tree=STRtree(areas)
        for tile in manifest['tiles']:
            y,x=map(int,tile['id'].split('_'));bounds=transform(PROJECT.transform,box(x*.005,y*.005,(x+1)*.005,(y+1)*.005))
            if not len(tree.query(bounds,predicate='intersects')):continue
            source=(STAGE/tile['file']).resolve();destination=(backup/source.name).resolve()
            assert source.is_relative_to(STAGE.resolve()) and destination.is_relative_to(backup.resolve())
            source.replace(destination);dirty.append(tile['id'])
        report['dirty_tiles']=dirty;report['backup']=str(backup)
        assert all(fingerprint(r)==protected[r['id']] for r in rules['roads'] if r['id'] in protected)
    write(ROOT/('Artifacts/road_curb_alignment_followup_proposal.json' if already_aligned else 'Artifacts/road_curb_alignment.json'),report)
    print(json.dumps({'applied':apply,'parts':len(proposals),'roads':len({p['road_id'] for p in proposals}),
        'protected_service_roads':len(protected),'dirty_tiles':len(report.get('dirty_tiles',[])),
        'start_street':[{'part':p['part'],'offset_m':p['alignment']['offset_from_previous_m'],'width_m':p['alignment']['width_m']} for p in proposals if p['road_id']=='way:29177019']},ensure_ascii=False),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');a=p.parse_args();propose(a.apply)
