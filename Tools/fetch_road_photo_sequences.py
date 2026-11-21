"""Exhaust the public frame pagination of discovered local imagery sequences."""
import concurrent.futures,datetime,hashlib,json,time,urllib.parse
from fetch_road_sources import request
from disk_guard import ROOT,check
RAW=ROOT/'Data/raw/roads/extensions'

def fetch():
    folder=RAW/'sequence_frames';folder.mkdir(exist_ok=True);check(512*1024**2)
    discovery=json.loads((RAW/'kartaview_photos.json').read_text(encoding='utf-8'))
    sequences=sorted({p['sequenceId'] for p in discovery})
    west,south,east,north=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    def sequence(seq):
        photos=[];pages=[];page=1;first_ids=set()
        while True:
            path=folder/f'{seq}_{page}.json'
            url='https://api.kartaview.org/2.0/photo/?'+urllib.parse.urlencode({'sequenceId':seq,'page':page,'itemsPerPage':150})
            for attempt in range(3):
                try:
                    payload=path.read_bytes() if path.exists() else request(url)
                    data=json.loads(payload)
                    if data.get('status',{}).get('apiCode')!=600:raise ValueError(str(data.get('status')))
                    if not path.exists():check(len(payload)*2);path.write_bytes(payload)
                    break
                except Exception:
                    if attempt==2:raise
                    time.sleep(2**attempt)
            result=data['result'];frames=result.get('data',[])
            if frames:
                first=frames[0]['id']
                if first in first_ids:raise ValueError('API repeated a page instead of advancing pagination')
                first_ids.add(first)
            local=[p for p in frames if p.get('lat') and p.get('lng') and west<=float(p['lng'])<=east and south<=float(p['lat'])<=north]
            photos.extend(local);pages.append({'page':page,'url':url,'sha256':hashlib.sha256(payload).hexdigest(),'count':len(frames),'local':len(local)})
            if not result.get('hasMoreData'):break
            if not frames:raise ValueError('Pagination claims more data after an empty page')
            page+=1;time.sleep(.15)
        print('Sequence',seq,':',len(pages),'pages;',len(photos),'local frames',flush=True)
        return {'sequence_id':seq,'pages':pages,'photos':photos,'pagination_complete':True}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(sequence,sequences))
    photos={p['id']:p for r in results for p in r.pop('photos')}
    report={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sequences':results,'local_unique_frames':len(photos),'all_pagination_complete':True}
    (RAW/'sequence_frames.json').write_text(json.dumps(list(photos.values()),ensure_ascii=False),encoding='utf-8')
    (ROOT/'Data/references/road_sequence_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('All sequence pages complete;',len(photos),'local frames',flush=True)

if __name__=='__main__':fetch()
