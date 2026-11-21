"""Select spatially independent frames, retaining dated reviewed references nearby."""
import argparse,collections,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'Dependencies/python'))
from shapely.geometry import Point,LineString
from shapely.ops import transform
from road_model import PROJECT
RAW=ROOT/'Data/raw/roads/extensions'

def select(batch='',partial=False,reserve=''):
    if partial:
        frames={}
        for path in (RAW/'sequence_frames').glob('*.json'):
            try:rows=json.loads(path.read_bytes())['result']['data']
            except (ValueError,OSError,KeyError):continue
            for p in rows:
                if p.get('lat') and p.get('lng') and -20.045<=float(p['lat'])<=-19.93 and -44.095<=float(p['lng'])<=-43.99:frames[p['id']]=p
        photos=list(frames.values())
    else:photos=json.loads((RAW/'sequence_frames.json').read_text(encoding='utf-8'))
    roads={r['id'].removeprefix('way:'):r for r in json.loads((ROOT/'Data/generated/road_rules.json').read_text(encoding='utf-8'))['roads']}
    lines={key:transform(PROJECT.transform,LineString(r['geometry'])) for key,r in roads.items()}
    reviewed=json.loads((ROOT/'Data/references/road_photo_observations.json').read_text(encoding='utf-8'))['observations']
    cells=collections.defaultdict(list);spacing=30.
    def neighbors(way,x,y):
        cx,cy=math.floor(x/spacing),math.floor(y/spacing)
        return (p for a in range(cx-1,cx+2) for b in range(cy-1,cy+2) for p in cells[(way,a,b)])
    def add(way,x,y):cells[(way,math.floor(x/spacing),math.floor(y/spacing))].append((x,y))
    for p in reviewed:add(p['way_id'],*PROJECT.transform(p['lon'],p['lat']))
    selected=[];counts=collections.Counter();ids={p['photo_id'] for p in reviewed}
    reserved=set()
    if reserve:
        for p in json.loads((RAW/('sequence_review_selected_'+reserve+'.json')).read_text(encoding='utf-8')):
            add(p['wayId'],*PROJECT.transform(float(p['lng']),float(p['lat'])));reserved.add(p['id'])
    for p in sorted(photos,key=lambda p:(p.get('shotDate',''),p['id']),reverse=True):
        way=p.get('wayId')
        if p['id'] in ids:counts['already_reviewed']+=1;continue
        if p['id'] in reserved:counts['reserved_in_prior_review_batch']+=1;continue
        if way not in roads:counts['no_current_eligible_osm_way']+=1;continue
        a=roads[way]['attributes']
        if a['bridge'] not in ('no','false','0') or a['tunnel'] not in ('no','false','0'):counts['bridge_tunnel_separate_item']+=1;continue
        x,y=PROJECT.transform(float(p['lng']),float(p['lat']))
        if lines[way].distance(Point(x,y))>25:counts['gps_not_safely_associated_to_current_way']+=1;continue
        if any((x-u)**2+(y-v)**2<=spacing**2 for u,v in neighbors(way,x,y)):
            counts['spatially_redundant_with_reference_within_30m']+=1;continue
        selected.append(p);add(way,x,y)
    suffix='_'+batch if batch else ''
    (RAW/('sequence_review_selected'+suffix+'.json')).write_text(json.dumps(selected,ensure_ascii=False),encoding='utf-8')
    report={'local_frames':len(photos),'selected_new_references':len(selected),'exclusions':dict(counts),'selection_spacing_m':spacing,'partial_metadata_snapshot':partial,
        'meaning':'Spatial coverage sampling of dated imagery, not a claim of exhaustive frame-by-frame visual inspection. Nearby frames do not supply independent metric road surveys. Selected references still require visual review; no material/paint automatically inferred from spacing alone.'}
    (ROOT/('Data/references/road_sequence_selection'+suffix+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(report,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--batch',default='');parser.add_argument('--partial',action='store_true');parser.add_argument('--reserve',default='');args=parser.parse_args();select(args.batch,args.partial,args.reserve)
