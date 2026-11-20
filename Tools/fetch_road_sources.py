"""Fetch the bounded municipal road references; preserve hashes and source metadata."""
import concurrent.futures
import hashlib
import json
import urllib.parse
import urllib.request
from pathlib import Path
from disk_guard import ROOT, check

RAW=ROOT/'Data/raw/roads'
CG='https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/'
LAYERS={
 'cg_pavement': CG+urllib.parse.quote('Mapa_Logradouros_Extensão_e_Pavimentação')+'/MapServer/1',
 'cg_edges': CG+'SIGM_BD_Publico/Malha_Viaria_Publico/FeatureServer/11',
 'cg_medians': CG+'SIGM_BD_Publico/Malha_Viaria_Publico/FeatureServer/3',
}

def request(url,params=None):
    body=urllib.parse.urlencode(params).encode() if params else None
    req=urllib.request.Request(url,data=body,headers={'User-Agent':'GTA-MUNDI/1.0 geographic-data-client'})
    with urllib.request.urlopen(req,timeout=90) as response: return response.read()

def fetch():
    check(256*1024**2);RAW.mkdir(parents=True,exist_ok=True)
    bbox=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    manifest={'bbox':bbox,'sources':[]}
    for key,layer in LAYERS.items():
        metadata=json.loads(request(layer+'?f=pjson'))
        ids=json.loads(request(layer+'/query',{'f':'json','where':'1=1','geometry':','.join(map(str,bbox)),
            'geometryType':'esriGeometryEnvelope','inSR':4326,'returnIdsOnly':'true'}))
        if 'error' in ids: raise RuntimeError(ids['error'])
        expected=sorted(ids.get('objectIds',[]));id_field=ids.get('objectIdFieldName')
        if not expected or not id_field:raise RuntimeError('Missing municipal ID index: '+key)
        folder=RAW/key;folder.mkdir(exist_ok=True)
        def page(offset):
            subset=expected[offset:offset+500];p=folder/(str(offset)+'.geojson')
            data=json.loads(p.read_bytes()) if p.exists() else None
            if not data or sorted(x['properties'][id_field] for x in data['features'])!=subset:
                b=request(layer+'/query',{'f':'geojson','objectIds':','.join(map(str,subset)),
                    'outFields':'*','outSR':4326,'returnGeometry':'true'})
                data=json.loads(b)
                if sorted(x['properties'][id_field] for x in data.get('features',[]))!=subset:
                    raise RuntimeError('Municipal road page differs from requested IDs: '+str(offset))
                p.write_bytes(b)
            return data['features'],{'file':str(p.relative_to(RAW)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
        features=[];pages=[]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for fs,info in pool.map(page,range(0,len(expected),500)):features.extend(fs);pages.append(info)
        destination=RAW/(key+'.geojson')
        destination.write_text(json.dumps({'type':'FeatureCollection','features':features},separators=(',',':')),encoding='utf-8')
        manifest['sources'].append({'key':key,'url':layer,'license':'CC BY 4.0; municipal open data catalog',
            'id_field':id_field,'count':len(features),'pages':pages,'file':destination.name,
            'sha256':hashlib.sha256(destination.read_bytes()).hexdigest()})
        (RAW/(key+'_metadata.json')).write_text(json.dumps(metadata,indent=2),encoding='utf-8')
        print(key,len(features),'verified features',flush=True)
    for key,package in [('pbh_pavement','trecho-com-pavimentacao'),('pbh_streets','trecho-logradouro-2')]:
        url='https://dados.pbh.gov.br/api/3/action/package_show?id='+package
        metadata=json.loads(request(url))['result']
        resources=sorted((r for r in metadata['resources'] if r.get('format','').lower()=='csv'),key=lambda r:r.get('name',''),reverse=True)
        resource=resources[0];p=RAW/(key+'.csv')
        if not p.exists() or hashlib.md5(p.read_bytes()).hexdigest()!=resource.get('hash','').lower():p.write_bytes(request(resource['url']))
        b=p.read_bytes()
        if resource.get('hash') and hashlib.md5(b).hexdigest()!=resource['hash'].lower():raise ValueError('PBH checksum mismatch')
        manifest['sources'].append({'key':key,'file':p.name,'url':resource['url'],'catalog':url,
            'license':metadata.get('license_title'),'resource_name':resource['name'],'md5':hashlib.md5(b).hexdigest(),
            'sha256':hashlib.sha256(b).hexdigest()})
        print(key,'published checksum verified',flush=True)
    (RAW/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    return manifest

if __name__=='__main__':fetch()
