"""Build bounded pedestrian routes from actual OSM ways near the regional spawn."""
import json, math, xml.etree.ElementTree as ET
from pathlib import Path
from prepare_world import ROOT, Elevation, Frame, road_width

def build_routes():
    config=json.loads((ROOT/'Config/start_location.json').read_text(encoding='utf-8'))
    lat,lon,h=config['latitude'],config['longitude'],config['altitude_ellipsoid_m']
    frame=Frame(lat,lon,h);elevation=Elevation()
    tree=ET.parse(ROOT/'Data/raw/industrial_barreiro.osm')
    nodes={n.get('id'):(float(n.get('lat')),float(n.get('lon'))) for n in tree.findall('node')}
    candidates=[]
    for way in tree.findall('way'):
        tags={t.get('k'):t.get('v') for t in way.findall('tag')}
        kind=tags.get('highway');walking=kind in ('footway','pedestrian','path','living_street')
        if not walking and kind not in ('residential','service','tertiary'):continue
        if tags.get('access') in ('no','private') or tags.get('foot')=='no':continue
        points=[nodes[n.get('ref')] for n in way.findall('nd') if n.get('ref') in nodes]
        points=[p for p in points if abs(p[0]-lat)<.006 and abs(p[1]-lon)<.006]
        if len(points)<2:continue
        distance=min(math.hypot((a-lat)*111320,(b-lon)*104600) for a,b in points)
        if distance>500:continue
        route=[]
        for a,b in zip(points,points[1:]):
            dy=(b[0]-a[0])*111320;dx=(b[1]-a[1])*104600;length=math.hypot(dx,dy)
            if length<.1 or length>250:continue
            steps=max(1,math.ceil(length/8));offset=0 if walking else road_width(tags)*.5+.8
            for i in range(steps):
                t=i/steps;la=a[0]+(b[0]-a[0])*t-dx/length*offset/111320
                lo=a[1]+(b[1]-a[1])*t+dy/length*offset/104600
                route.append([la,lo,elevation.height(la,lo)])
        if len(route)<3:continue
        nearest=min(range(len(route)),key=lambda i:math.hypot((route[i][0]-lat)*111320,(route[i][1]-lon)*104600))
        route=(route[nearest:] if len(route)-nearest>=nearest+1 else list(reversed(route[:nearest+1])))[:70]
        if len(route)<3:continue
        candidates.append((distance+(0 if walking else 120),{'osm_way':'way:'+way.get('id'),'name':tags.get('name',''),'sidewalk_estimated':not walking,'points':route}))
    selected=[entry for _,entry in sorted(candidates,key=lambda item:item[0])[:12]]
    result={'source':'OpenStreetMap contributors / Copernicus DEM / NGA EGM2008','license':'See CREDITS.md','routes':selected}
    destination=ROOT/'Data/generated/npc_routes.json';destination.write_text(json.dumps(result,separators=(',',':')),encoding='utf-8')
    print(f'{len(selected)} mapped pedestrian routes; {sum(len(r["points"]) for r in selected)} waypoints')
    return result

if __name__=='__main__':build_routes()
