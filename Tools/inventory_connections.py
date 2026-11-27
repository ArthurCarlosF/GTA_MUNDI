"""Inventory OSM connections and independent municipal evidence, without installing."""
import csv,json,sys,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
from shapely.geometry import shape,LineString,Polygon,box,mapping
from shapely import from_wkt
from shapely.ops import transform
from shapely.strtree import STRtree
from road_model import PROJECT,UNPROJECT,attributes
from fetch_connection_sources import RAW,save

def active(tags,key):return tags.get(key,'no') not in ('no','false','0')
def inventory():
    world=json.loads((ROOT/'Data/generated/world.json').read_bytes());region=box(*world['bbox'])
    ways=json.loads((ROOT/'Data/raw/roads/extensions/osm_roads_current.json').read_bytes())['elements']
    evidence=[]
    for key in ('cg_stairs','cg_viaducts','cg_tunnels','cg_bridges'):
        for f in json.loads((RAW/(key+'.geojson')).read_bytes())['features']:
            if f.get('geometry'):
                g=transform(PROJECT.transform,shape(f['geometry']))
                # ArcGIS exports some structure outlines as closed lines. A
                # centerline inside a wide outline must match its interior,
                # not merely lie within 5 m of the perimeter.
                if g.geom_type=='LineString' and g.is_ring:
                    polygon=Polygon(g)
                    if polygon.is_valid and polygon.area>2:g=polygon
                evidence.append({'id':key+':'+str(f['properties']['OBJECTID']),
                    'geometry':g,'properties':f['properties'],'provider':'GeoContagem'})
    with (RAW/'pbh_structures.csv').open(encoding='utf-8-sig',newline='') as stream:
        for r in csv.DictReader(stream,delimiter=';'):
            g=from_wkt(r['GEOMETRIA'])
            if transform(UNPROJECT.transform,g).intersects(region):evidence.append({'id':'pbh:'+r['ID_OBRART'],
                'geometry':g,'properties':{k:v for k,v in r.items() if k!='GEOMETRIA'},'provider':'PBH'})
    tree=STRtree([e['geometry'] for e in evidence]);records=[];matched=set()
    for way in ways:
        t=way.get('tags',{});kind=t.get('highway')
        if not kind or kind in ('construction','proposed','services','platform','corridor'):continue
        bridge=active(t,'bridge');tunnel=active(t,'tunnel');steps=kind=='steps'
        if not (bridge or tunnel or steps or kind in ('footway','path','pedestrian','cycleway')):continue
        coords=[(p['lon'],p['lat']) for p in way.get('geometry',[]) if p and 'lon' in p]
        if len(coords)<2:continue
        line=transform(PROJECT.transform,LineString(coords))
        if not line.intersects(transform(PROJECT.transform,region)):continue
        hits=[]
        for i in tree.query(line,predicate='dwithin',distance=12):
            e=evidence[i];g=e['geometry'];overlap=line.intersection(g.buffer(5)).length/line.length
            if overlap<.3:continue
            hits.append({'id':e['id'],'provider':e['provider'],'properties':e['properties'],'coverage_fraction':round(overlap,3)})
            matched.add(e['id'])
        records.append({'id':'way:'+str(way['id']),'nodes':way.get('nodes',[]),'tags':t,'geometry':coords,
            'length_m':round(line.length,3),'attributes':attributes(t),
            'kind':'stairs' if steps else 'bridge' if bridge else 'tunnel' if tunnel else 'path',
            'bridge':bridge,'tunnel':tunnel,'municipal_matches':hits})
    unmatched=[{'id':e['id'],'provider':e['provider'],'properties':e['properties'],
        'geometry':mapping(transform(UNPROJECT.transform,e['geometry']))} for e in evidence if e['id'] not in matched]
    report={'bbox':world['bbox'],'connections':records,'counts':dict(Counter(r['kind'] for r in records)),
        'municipal_evidence':len(evidence),'unmatched_municipal':unmatched,
        'note':'Matched outlines constrain plan position only; none of these municipal structure layers supplies deck elevations. Mixed stair/ramp/footbridge class is not proof of stairs. No install performed.'}
    save(RAW/'inventory.json',report)
    save(ROOT/'Artifacts/connection_inventory.json',{k:v for k,v in report.items() if k!='connections'})
    print(report['counts'],'municipal',len(evidence),'unmatched',len(unmatched),flush=True)
    # Keep only local contours, in source CRS, retaining their documented elevation field.
    source=json.loads((RAW/'pbh_contours_5m.json').read_bytes());selected=[];bounds=transform(PROJECT.transform,region).buffer(100)
    for f in source['features']:
        if f.get('geometry') and shape(f['geometry']).intersects(bounds):selected.append(f)
    save(RAW/'local_contours_5m.geojson',{'type':'FeatureCollection','features':selected})
    print('Local contours',len(selected),'properties',selected[0]['properties'] if selected else {},flush=True)
if __name__=='__main__':inventory()
