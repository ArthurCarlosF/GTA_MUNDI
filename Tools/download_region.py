"""Download bounded real OSM map extracts, serially and with resumable cache.
16 ordinary API map requests for the requested Industrial/Barreiro corridor.
"""
import hashlib,json,time,urllib.request,urllib.error,xml.etree.ElementTree as ET
from pathlib import Path
from disk_guard import check,ROOT
SOUTH,WEST,NORTH,EAST=-20.045,-44.095,-19.93,-43.99
folder=ROOT/'Data/raw/osm';folder.mkdir(parents=True,exist_ok=True)
def fetch(bbox,name):
    out=folder/(name+'.osm')
    if out.exists():return [out]
    check(100*1024**2)
    url='https://api.openstreetmap.org/api/0.6/map?bbox='+','.join(f'{v:.7f}' for v in bbox)
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'GTA-MUNDI-Development/0.1 (regional exploration prototype)'})
        with urllib.request.urlopen(req,timeout=90) as response:
            data=response.read(100*1024**2)
        ET.fromstring(data)
        out.write_bytes(data)
        print(name,len(data),'bytes',flush=True);time.sleep(1)
        return [out]
    except urllib.error.HTTPError as error:
        if error.code!=400:raise
        w,s,e,n=bbox
        if e-w<.003:raise
        m=(w+e)/2
        return fetch((w,s,m,n),name+'a')+fetch((m,s,e,n),name+'b')
files=[]
for y in range(4):
 for x in range(4):
    bbox=(WEST+(EAST-WEST)*x/4,SOUTH+(NORTH-SOUTH)*y/4,WEST+(EAST-WEST)*(x+1)/4,SOUTH+(NORTH-SOUTH)*(y+1)/4)
    files+=fetch(bbox,f'industrial_{y}_{x}')
merged=ET.Element('osm',version='0.6',generator='GTA_MUNDI regional merge');seen={}
for path in files:
 for e in ET.parse(path).getroot():
    if e.tag not in ('node','way','relation'):continue
    key=(e.tag,e.get('id'))
    if key not in seen or int(e.get('version','0'))>int(seen[key].get('version','0')):seen[key]=e
for key in sorted(seen):merged.append(seen[key])
destination=ROOT/'Data/raw/industrial_barreiro.osm';ET.ElementTree(merged).write(destination,encoding='utf-8',xml_declaration=True)
manifest={'bbox':[WEST,SOUTH,EAST,NORTH],'source':'https://api.openstreetmap.org/api/0.6/map','attribution':'© OpenStreetMap contributors','license':'https://www.openstreetmap.org/copyright','files':[{'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files],'counts':{t:sum(k[0]==t for k in seen) for t in ('node','way','relation')}}
(ROOT/'Data/osm_provenance.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(manifest['counts']),flush=True)
