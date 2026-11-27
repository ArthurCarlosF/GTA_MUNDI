"""Cache a bounded, auditable inventory for physical city connections."""
import concurrent.futures,datetime,hashlib,json,urllib.parse
from disk_guard import ROOT,check
from fetch_road_sources import request

RAW=ROOT/'Data/raw/connections'
def save(path,value):
    payload=json.dumps(value,ensure_ascii=False,indent=2).encode();check(len(payload)*2)
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(payload)
def get(url):
    try:return {'url':url,'data':json.loads(request(url))}
    except Exception as error:return {'url':url,'error':str(error)}
def survey():
    check(512*1024**2);RAW.mkdir(parents=True,exist_ok=True)
    urls=['https://dados.pbh.gov.br/api/3/action/package_search?'+urllib.parse.urlencode({'q':q,'rows':100})
        for q in ('viaduto','ponte','passarela','tunel','trincheira','curva nivel','ponto cotado','modelo terreno')]
    base='https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/'
    urls += [base+p+'?f=pjson' for p in ('','SIGM_BD_Publico','Hosted')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(get,urls))
    save(RAW/'catalogues.json',result)
    packages={};services={}
    for item in result:
        for p in item.get('data',{}).get('result',{}).get('results',[]):packages[p['name']]=p
        for s in item.get('data',{}).get('services',[]):services[(s['name'],s['type'])]=s
    save(RAW/'pbh_packages.json',list(packages.values()))
    selected=[s for s in services.values() if any(w in s['name'].lower() for w in ('malha','altim','relevo','topograf','curva'))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        layers=list(pool.map(get,[base+urllib.parse.quote(s['name'],safe='/')+'/'+s['type']+'/layers?f=pjson' for s in selected]))
    save(RAW/'contagem_layers.json',layers)
    report={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'bbox':json.loads((ROOT/'Data/generated/world.json').read_bytes())['bbox'],
        'packages':[{'name':p['name'],'title':p['title'],'license':p.get('license_title'),
            'resources':[{k:r.get(k) for k in ('id','name','url','format','hash','size')} for r in p['resources']]} for p in packages.values()],
        'layers':[{'url':x['url'],'error':x.get('error'),'layers':[{'id':l['id'],'name':l['name'],
            'hasZ':l.get('hasZ'),'fields':[(f['name'],f.get('type')) for f in l.get('fields',[])]} for l in x.get('data',{}).get('layers',[])]} for x in layers],
        'errors':[{'url':x['url'],'error':x['error']} for x in result+layers if 'error' in x]}
    save(RAW/'survey.json',report)
    for p in report['packages']:print('PBH',p['name'],[(r['name'],r['format'],r['size']) for r in p['resources']],flush=True)
    for x in report['layers']:print('CG',x['url'],[(l['id'],l['name'],l['hasZ'],l['fields']) for l in x['layers']],flush=True)
    print('ERRORS',report['errors'],flush=True)
def download():
    check(1024**3);sources=[];bbox=json.loads((ROOT/'Data/generated/world.json').read_bytes())['bbox']
    base='https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/SIGM_BD_Publico/'
    for key,service in [('cg_stairs','Malha_Viaria_Publico/FeatureServer/4'),('cg_viaducts','Malha_Viaria_Publico/FeatureServer/5'),
            ('cg_tunnels','Malha_Viaria_Publico/FeatureServer/6'),('cg_bridges','Malha_Viaria_Publico/FeatureServer/7'),
            ('cg_benchmarks','Planialtimetria_Publico/FeatureServer/1')]:
        url=base+service;metadata=json.loads(request(url+'?f=pjson'));save(RAW/(key+'_metadata.json'),metadata)
        response=json.loads(request(url+'/query',{'f':'json','where':'1=1','geometry':','.join(map(str,bbox)),
            'geometryType':'esriGeometryEnvelope','inSR':4326,'returnIdsOnly':'true'}))
        if 'error' in response:raise RuntimeError(response['error'])
        expected=sorted(response.get('objectIds') or []);field=response.get('objectIdFieldName');features=[]
        for offset in range(0,len(expected),250):
            ids=expected[offset:offset+250]
            data=json.loads(request(url+'/query',{'f':'geojson','objectIds':','.join(map(str,ids)),'outFields':'*','outSR':4326,'returnGeometry':'true'}))
            if sorted(f['properties'][field] for f in data.get('features',[]))!=ids:raise ValueError('Incomplete connection source page')
            features.extend(data['features'])
        path=RAW/(key+'.geojson');save(path,{'type':'FeatureCollection','features':features})
        sources.append({'key':key,'url':url,'count':len(features),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'license':'Municipal open data catalogue CC BY4.0','hasZ':metadata.get('hasZ')});print(key,len(features),flush=True)
    packages=json.loads((RAW/'pbh_packages.json').read_bytes())
    for key,name,fmt in [('pbh_structures','obra-de-arte-em-logradouro-publico','CSV'),('pbh_contours_5m','curva-de-nivel-de-5m','JSON')]:
        package=next(p for p in packages if p['name']==name)
        resource=max((r for r in package['resources'] if r['format'].upper()==fmt),key=lambda r:r['name'])
        check((resource.get('size') or 512*1024**2)*2);path=RAW/(key+'.'+fmt.lower())
        # Reuse only the same recorded resource, never an arbitrary file left
        # under a generic filename after a catalogue update.
        old=json.loads((RAW/'sources.json').read_bytes()) if (RAW/'sources.json').exists() else {'sources':[]}
        match=next((s for s in old['sources'] if s['key']==key and s.get('resource')==resource['name']),None)
        if not path.exists() or not match or hashlib.sha256(path.read_bytes()).hexdigest()!=match['sha256']:path.write_bytes(request(resource['url']))
        if resource.get('hash') and hashlib.md5(path.read_bytes()).hexdigest()!=resource['hash']:raise ValueError('Published PBH checksum differs')
        sources.append({'key':key,'url':resource['url'],'license':package.get('license_title'),'resource':resource['name'],
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size})
        if key=='pbh_structures':
            for r in package['resources']:
                if r['format']=='PDF':(RAW/'pbh_structures_dictionary.pdf').write_bytes(request(r['url']))
        print(key,path.stat().st_size,flush=True)
    save(RAW/'sources.json',{'bbox':bbox,'sources':sources})
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--download',action='store_true');args=p.parse_args()
    if args.download:download()
    else:survey()
