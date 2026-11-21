"""Cache selected current official CSVs and dictionaries with published checksums."""
import concurrent.futures,datetime,hashlib,json,time
from pathlib import Path
from fetch_road_sources import request
from disk_guard import ROOT,check

RAW=ROOT/'Data/raw/roads/extensions'
SELECTED=('circulacao-viaria2','trecho-com-pavimentacao-3','meio-fio-quadra','trecho-com-meio-fio',
          'faixa-de-rodagem-rodovia','espaco-operacional','velocidade-nos-corredores','quadra-viaria',
          'canteiro-central','classificacao-de-calcadas-lei-11181','fiscalizacao-eletronica','circulacao-viaria-no-do-trecho')
def fetch():
    check(512*1024**2);RAW.mkdir(parents=True,exist_ok=True)
    catalogue=json.loads((ROOT/'Data/raw/roads/catalogue_audit/summary.json').read_text(encoding='utf-8'))
    by_name={p['name']:p for p in catalogue['packages']};jobs=[]
    additional=ROOT/'Data/raw/roads/catalogue_audit/additional_searches.json'
    for result in json.loads(additional.read_text(encoding='utf-8')) if additional.exists() else []:
        for p in result['result']['results']:by_name[p['name']]=p
    for name in SELECTED:
        p=by_name[name];csvs=sorted((r for r in p['resources'] if r.get('format','').lower()=='csv'),key=lambda r:r.get('name',''),reverse=True)
        for r in csvs[:1]+[r for r in p['resources'] if r.get('format','').lower()=='pdf'][:1]:jobs.append((name,p,r))
    def download(job):
        name,package,r=job;path=RAW/(name+'.'+r['format'].lower());last=None
        for attempt in range(3):
            try:
                if not path.exists() or (r.get('hash') and hashlib.md5(path.read_bytes()).hexdigest()!=r['hash'].lower()):
                    data=request(r['url']);check(len(data)*2);path.write_bytes(data)
                data=path.read_bytes();md5=hashlib.md5(data).hexdigest()
                if r.get('hash') and len(r['hash'])==32 and md5!=r['hash'].lower():raise ValueError('Published checksum differs')
                result={'key':name,'file':path.name,'url':r['url'],'resource_name':r['name'],'md5':md5,
                    'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'license':package['license_title']}
                print('READY',path.name,len(data),flush=True);return result
            except Exception as error:last=str(error);time.sleep(attempt+1)
        return {'key':name,'url':r['url'],'error':last}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(download,jobs))
    manifest={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':results}
    (RAW/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    for result in results:
        if result.get('error'):print('ERROR',result,flush=True)
    return manifest

if __name__=='__main__':fetch()
