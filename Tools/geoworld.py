"""Offline OSM XML importer. No credentials, network dependency, or invented data."""
import argparse, json, math, xml.etree.ElementTree as ET
from pathlib import Path

def convert(source):
    tree=ET.parse(source); nodes={n.attrib['id']:(float(n.attrib['lat']),float(n.attrib['lon'])) for n in tree.findall('node')}
    result={'source':'OpenStreetMap contributors','license':'ODbL 1.0','segments':[],'buildings':[],'warnings':[]}
    seen=set()
    for way in tree.findall('way'):
        identity=way.attrib['id']
        if identity in seen: continue
        seen.add(identity)
        tags={t.attrib['k']:t.attrib['v'] for t in way.findall('tag')}
        refs=[n.attrib['ref'] for n in way.findall('nd')]
        if any(r not in nodes for r in refs):
            result['warnings'].append('Missing nodes in way '+identity);continue
        points=[nodes[r] for r in refs]
        if 'highway' in tags:
            for i,(a,b) in enumerate(zip(points,points[1:])):
                if a!=b:result['segments'].append({'id':identity+':'+str(i),'a':a,'b':b,'width_m':6,'width_estimated':True})
        if tags.get('building') not in (None,'no') and len(points)>=4 and refs[0]==refs[-1]:
            points=points[:-1];lat=sum(p[0] for p in points)/len(points);lon=sum(p[1] for p in points)/len(points)
            height=9.;estimated=True
            try:
                height=float(tags['height'].removesuffix(' m'));estimated=False
            except (KeyError,ValueError):
                try:height=float(tags['building:levels'])*3
                except (KeyError,ValueError):pass
            result['buildings'].append({'id':identity,'lat':lat,'lon':lon,'height_m':max(1,min(height,500)),'height_estimated':estimated,
                'east_m':max(1,(max(p[1] for p in points)-min(p[1] for p in points))*111319.49*math.cos(math.radians(lat))),
                'north_m':max(1,(max(p[0] for p in points)-min(p[0] for p in points))*111319.49),'footprint':points,'geometry':'approximate axis-aligned bounding box'})
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('osm');p.add_argument('--output',default='Data/region.json');a=p.parse_args()
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);data=convert(a.osm);out.write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(len(data['segments']),'road segments;',len(data['buildings']),'approximate buildings;',len(data['warnings']),'warnings')
