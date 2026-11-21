"""Reaudit staged circulation metadata conservatively without rebuilding pavement."""
import json,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
from shapely.geometry import LineString,Point
from shapely.ops import transform,substring
from pyproj import Transformer
from prepare_roads import ROOT,STAGE,write
from prepare_world import Frame
from road_extensions import ExtensionIndex
from road_model import PROJECT
import numpy as np

def finalize():
    index=ExtensionIndex();rules=json.loads((STAGE/'road_rules.json').read_bytes());by_id={};counts=Counter()
    for road in rules['roads']:
        line=transform(PROJECT.transform,LineString(road['geometry']));a=road['attributes'];by_id[road['id']]=(road,line)
        for p in road['parts']:
            p['direction']=a['direction'];p['direction_source']=a['direction_source'];p['direction_estimated']=a['direction_source'].startswith('OSM default');p['circulation']=None
            if not p['direction_estimated'] or not a['car_access']:continue
            piece=substring(line,p['from_m'],min(line.length,p['to_m']));offset=p.get('center_offset_m',0)
            if offset:
                moved=piece.offset_curve(offset,join_style='mitre')
                if not moved.is_empty and moved.geom_type=='LineString':piece=moved
            flow=index.direction(piece,road['name'],p['width_m'])
            if flow:p['direction']=flow['direction'];p['direction_source']=flow['provider'];p['circulation']=flow;counts['municipal_direction_parts']+=1
    write(STAGE/'road_rules.json',rules)
    manifest=json.loads((STAGE/'roads.json').read_bytes());inverse=Transformer.from_crs(4978,4979,always_xy=True)
    for number,tile in enumerate(manifest['tiles']):
        path=STAGE/tile['file'];data=json.loads(path.read_bytes());frame=Frame(*data['anchor'])
        for info in data.get('road_info',[]):
            road,line=by_id[info['id']]
            if 'from_m' in info:part=min(road['parts'],key=lambda p:abs(p['from_m']-info['from_m']))
            else:
                xy=np.asarray(info['points']).mean(axis=0);absolute=frame.origin+frame.basis.T@np.array([xy[0],xy[1],0.])
                lon,lat,_=inverse.transform(*absolute);along=line.project(Point(*PROJECT.transform(lon,lat)))
                part=min(road['parts'],key=lambda p:abs((p['from_m']+p['to_m'])*.5-along))
            info.update(from_m=part['from_m'],direction=part['direction'],direction_estimated=part['direction_estimated'])
        tile['sha256']=write(path,data)
        if number%100==0:print('Final road metadata',number+1,'/',len(manifest['tiles']),flush=True)
    manifest['stats']['municipal_direction_parts']=counts['municipal_direction_parts']
    manifest['limitations']=[s.replace('PBH directions inferred from aligned directed geometry are labelled estimated; explicit OSM oneway remains authoritative.',
        'PBH opposing flows within the same carriageway only corroborate a possible two-way street, labelled estimated. Missing reverse geometry never creates a one-way restriction; explicit OSM oneway remains authoritative.') for s in manifest['limitations']]
    write(STAGE/'roads.json',manifest);write(ROOT/'Artifacts/road_fidelity_report.json',manifest)
    print('Conservative circulation metadata finalized',dict(counts),flush=True)

if __name__=='__main__':finalize()
