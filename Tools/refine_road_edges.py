"""Fill still-estimated profiles using surveyed non-kerb/highway edge pairs."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'Dependencies/python'))
from shapely.geometry import LineString,box
from shapely.ops import transform,substring
from shapely.strtree import STRtree
from road_extensions import ExtensionIndex
from road_model import PROJECT
from prepare_roads import STAGE,RAW,write

def refine():
    index=ExtensionIndex();rules=json.loads((STAGE/'road_rules.json').read_bytes());areas=[];changed=0;length=0
    for road in rules['roads']:
        a=road['attributes']
        if not a['car_access'] or not a['width_estimated'] or a['bridge'] not in ('no','false','0') or a['tunnel'] not in ('no','false','0'):continue
        line=transform(PROJECT.transform,LineString(road['geometry']))
        for part in road['parts']:
            if part.get('curb_measurement') or part.get('edge_measurement'):continue
            piece=substring(line,part['from_m'],min(line.length,part['to_m']));m=index.width(piece)
            if not m or not any('without kerb' in s['provider'] or 'highway edge' in s['provider'] for s in m['sources']):continue
            part.update(width_m=m['width_m'],center_offset_m=m['center_offset_m'],edge_measurement=m)
            if part['surface']=='unknown' and m['surface']:part.update(surface=m['surface'],surface_source='Mapped opposing non-kerb road-edge classification')
            areas.append(piece.buffer(50));changed+=1;length+=piece.length
    write(STAGE/'road_rules.json',rules);manifest=json.loads((STAGE/'roads.json').read_bytes())
    manifest['stats']['nonkerb_edge_profile_parts']=changed;manifest['stats']['nonkerb_edge_profile_m']=length
    write(STAGE/'roads.json',manifest)
    tree=STRtree(areas);backup=RAW/('pre_edge_refinement_'+time.strftime('%Y%m%d-%H%M%S'));backup.mkdir();dirty=[]
    assert backup.resolve().is_relative_to(RAW.resolve())
    for tile in manifest['tiles']:
        y,x=map(int,tile['id'].split('_'));bounds=transform(PROJECT.transform,box(x*.005,y*.005,(x+1)*.005,(y+1)*.005))
        if not len(tree.query(bounds,predicate='intersects')):continue
        source=(STAGE/tile['file']).resolve();assert source.is_relative_to(STAGE.resolve());destination=(backup/source.name).resolve();assert destination.is_relative_to(backup.resolve())
        source.replace(destination);dirty.append(tile['id'])
    write(RAW/'nonkerb_refinement.json',{'parts':changed,'length_m':length,'tiles':dirty,'measurement_edges':len(index.measurement_edges),'backup':str(backup)})
    print('Additional road-edge profiles:',changed,'parts;',round(length/1000,2),'km;',len(dirty),'tiles queued',flush=True)

if __name__=='__main__':refine()
