"""Bounded alternative-source checks: current OSM, federal data and open imagery."""
import datetime,hashlib,json,time,urllib.parse,urllib.request
from fetch_road_sources import request
from disk_guard import ROOT,check

RAW=ROOT/'Data/raw/roads/extensions'
def fetch():
    check(512*1024**2);RAW.mkdir(parents=True,exist_ok=True);results=[]
    west,south,east,north=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    query=f'[out:json][timeout:120];way["highway"]({south},{west},{north},{east});out body geom;'
    path=RAW/'osm_roads_current.json'
    if not path.exists():
        for endpoint in ('https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter'):
            try:
                req=urllib.request.Request(endpoint,data=urllib.parse.urlencode({'data':query}).encode(),headers={'User-Agent':'GTA-MUNDI/1.0 road-survey'})
                with urllib.request.urlopen(req,timeout=150) as response:data=response.read(80*1024**2)
                value=json.loads(data)
                if value.get('remark') or not value.get('elements'):raise ValueError('Incomplete Overpass response')
                check(len(data)*2);path.write_bytes(data);results.append({'key':'osm_current','url':endpoint,'query':query,'file':path.name,
                    'sha256':hashlib.sha256(data).hexdigest(),'timestamp':value.get('osm3s',{}).get('timestamp_osm_base'),'count':len(value['elements'])});break
            except Exception as e:results.append({'key':'osm_current','url':endpoint,'error':str(e)});time.sleep(3)
    else:
        value=json.loads(path.read_bytes());results.append({'key':'osm_current','file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'timestamp':value.get('osm3s',{}).get('timestamp_osm_base'),'count':len(value['elements']),'query':query,'url':'https://overpass-api.de/api/interpreter'})
    for key,url,filename in [
      ('dnit_speed','https://servicos.dnit.gov.br/dadosabertos/dataset/afb1da02-221b-462b-a3e1-1b11dffb495b/resource/32ece134-15bf-40be-9582-d8889e71062e/download/cgpert___pncv___07_2026.xlsx','dnit_speed.xlsx'),
      ('dnit_pavement','https://servicos.dnit.gov.br/dadosabertos/dataset/b41e3382-79f5-4b1d-b936-dc75aaa82dfa/resource/d1edf904-efd9-4ca0-9e59-1560ac6acb94/download/levantamentos_pavimentada_2026_10.csv','dnit_pavement.csv'),
      ('panoramax','https://api.panoramax.xyz/api/search?'+urllib.parse.urlencode({'bbox':f'{west},{south},{east},{north}','limit':1}),'panoramax.json')]:
        last=None
        for attempt in range(3):
            try:
                p=RAW/filename
                if not p.exists():data=request(url);check(len(data)*2);p.write_bytes(data)
                result={'key':key,'url':url,'file':filename,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                if key=='panoramax':result['response']=json.loads(p.read_bytes())
                results.append(result);print('READY',key,result['bytes'],flush=True);break
            except Exception as e:last=str(e);time.sleep(2*(attempt+1))
        else:results.append({'key':key,'url':url,'error':last})
    report={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':results}
    (RAW/'alternative_manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    for r in results:print(r['key'],r.get('count',r.get('error','ready')),flush=True)

if __name__=='__main__':fetch()
