"""Resumable, bounded OSM extraction. Existing geographic coverage is never shrunk."""
import argparse,hashlib,json,math,time,urllib.request,urllib.error,xml.etree.ElementTree as ET
from pathlib import Path
from disk_guard import check,ROOT
DEFAULT_BOUNDS=(-44.095,-20.045,-43.99,-19.93)
def expanded_bounds(radius,latitude,longitude,existing=None):
    if not all(math.isfinite(v) for v in (radius,latitude,longitude)) or not 0<radius<=12000 or abs(latitude)>85 or abs(longitude)>179:
        raise ValueError('Supported regional expansion: radius 1..12000 m, away from poles/dateline. Use larger regional extracts beyond this.')
    dy=radius/110574;dx=radius/(111320*math.cos(math.radians(latitude)))
    bbox=(longitude-dx,latitude-dy,longitude+dx,latitude+dy)
    if existing:bbox=(min(bbox[0],existing[0]),min(bbox[1],existing[1]),max(bbox[2],existing[2]),max(bbox[3],existing[3]))
    return bbox
def collect(bbox):
    west,south,east,north=bbox;nx=math.ceil((east-west)/.03);ny=math.ceil((north-south)/.03)
    if not 0<nx*ny<=100:raise ValueError('Area too large for bounded API requests. Use a regional PBF extract.')
    folder=ROOT/'Data/raw/osm';folder.mkdir(parents=True,exist_ok=True)
    def fetch(bounds,name):
        out=folder/(name+'.osm')
        if out.exists():return [out]
        check(100*1024**2)
        url='https://api.openstreetmap.org/api/0.6/map?bbox='+','.join(f'{v:.7f}' for v in bounds)
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'GTA-MUNDI-Development/0.1 (regional exploration prototype)'})
            with urllib.request.urlopen(req,timeout=90) as response:data=response.read(100*1024**2)
            ET.fromstring(data);out.write_bytes(data);print(name,len(data),'bytes',flush=True);time.sleep(1)
            return [out]
        except urllib.error.HTTPError as error:
            if error.code!=400:raise
            w,s,e,n=bounds
            if e-w<.003:raise
            m=(w+e)/2
            return fetch((w,s,m,n),name+'a')+fetch((m,s,e,n),name+'b')
    files=[]
    for y in range(ny):
     for x in range(nx):
        bounds=(west+(east-west)*x/nx,south+(north-south)*y/ny,west+(east-west)*(x+1)/nx,south+(north-south)*(y+1)/ny)
        name=f'industrial_{y}_{x}' if tuple(bbox)==DEFAULT_BOUNDS and nx==ny==4 else 'bbox_'+hashlib.sha256(json.dumps(bounds).encode()).hexdigest()[:16]
        files+=fetch(bounds,name)
    merged=ET.Element('osm',version='0.6',generator='GTA_MUNDI regional merge');seen={}
    for path in files:
     for e in ET.parse(path).getroot():
        if e.tag not in ('node','way','relation'):continue
        k=(e.tag,e.get('id'))
        if k not in seen or int(e.get('version','0'))>int(seen[k].get('version','0')):seen[k]=e
    for k in sorted(seen):merged.append(seen[k])
    ET.ElementTree(merged).write(ROOT/'Data/raw/industrial_barreiro.osm',encoding='utf-8',xml_declaration=True)
    manifest={'bbox':bbox,'source':'https://api.openstreetmap.org/api/0.6/map','attribution':'© OpenStreetMap contributors','license':'https://www.openstreetmap.org/copyright','files':[{'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files],'counts':{t:sum(k[0]==t for k in seen) for t in ('node','way','relation')}}
    (ROOT/'Data/osm_provenance.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(manifest['counts']),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--radius-m',type=float);args=parser.parse_args()
    existing=json.loads((ROOT/'Data/osm_provenance.json').read_text(encoding='utf-8'))['bbox'] if (ROOT/'Data/osm_provenance.json').exists() else None
    bbox=existing or DEFAULT_BOUNDS
    if args.radius_m:
        config=json.loads((ROOT/'Config/start_location.json').read_text(encoding='utf-8'))
        if not config['configured']:raise ValueError('Configure the geographic origin first')
        bbox=expanded_bounds(args.radius_m,config['latitude'],config['longitude'],existing)
        if existing and tuple(bbox)==tuple(existing) and (ROOT/'Data/raw/industrial_barreiro.osm').exists():
            print('Requested radius already covered; cached data preserved.');raise SystemExit(0)
    collect(tuple(bbox))
