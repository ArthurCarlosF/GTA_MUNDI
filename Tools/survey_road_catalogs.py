"""Inventory public road catalogues before deciding automatic-source exhaustion."""
import concurrent.futures,datetime,json,re,unicodedata,urllib.parse
from pathlib import Path
from fetch_road_sources import request
from disk_guard import ROOT,check

RAW=ROOT/'Data/raw/roads/catalogue_audit'
WORDS=('viari','logradouro','paviment','asfalto','veloc','transit','mobil','ciclovi','passeio','calcada','transcon','sinal','faixa','radar','fiscaliza','trafego')
def plain(s):return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
def get(url):
    try:
        value=json.loads(request(url));return {'url':url,'data':value}
    except Exception as error:return {'url':url,'error':str(error)}

def survey():
    check(256*1024**2);RAW.mkdir(parents=True,exist_ok=True)
    queries=('circulacao','velocidade','passeio','logradouro','sinalizacao','pavimentacao','faixa','meio fio',
             'canteiro','calcada','faixa transito','sinalizacao horizontal','organization:bhtrans')
    urls=['https://dados.pbh.gov.br/api/3/action/package_search?'+urllib.parse.urlencode({'q':q,'rows':100}) for q in queries]
    base='https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/'
    urls += [base+folder+'?f=pjson' for folder in ('','SIGM_BD_Publico','Hosted')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(get,urls))
    packages={};services={}
    for result in results:
        data=result.get('data',{})
        for p in data.get('result',{}).get('results',[]):packages[p['name']]=p
        for s in data.get('services',[]):
            if any(word in plain(s['name']) for word in WORDS):services[(s['name'],s['type'])]=s
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        metadata=list(pool.map(get,[base+urllib.parse.quote(s['name'],safe='/')+'/'+s['type']+'/layers?f=pjson' for s in services.values()]))
    report={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'queries':results,'contagem_layer_metadata':metadata}
    (RAW/'catalogues.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    summary={'packages':[{k:p.get(k) for k in ('name','title','notes','license_title','resources')} for p in packages.values()],
             'services':[{'url':m['url'],'error':m.get('error'),'layers':[{'id':l.get('id'),'name':l.get('name'),
                 'fields':[f['name'] for f in l.get('fields',[])]} for l in m.get('data',{}).get('layers',[])]} for m in metadata]}
    (RAW/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    for p in summary['packages']:
        print('PBH',p['name'],':',p['title'],flush=True)
    for s in summary['services']:
        print('CONTAGEM',s['url'],s.get('error') or [(l['id'],l['name'],l['fields']) for l in s['layers']],flush=True)
    print('Road catalogue inventory saved:',len(packages),'datasets,',len(metadata),'services',flush=True)

if __name__=='__main__':survey()
