"""Check bounded public street-photo coverage without downloading any photographs."""
import concurrent.futures,datetime,json,math,time,urllib.parse,urllib.request
from pathlib import Path
from disk_guard import ROOT,check

def audit():
    check(32*1024**2);folder=ROOT/'Data/raw/roads/extensions/kartaview_coverage';folder.mkdir(parents=True,exist_ok=True)
    west,south,east,north=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    # <=650 m cell diagonals fit inside the documented 500 m search radius.
    nx=math.ceil((east-west)*104700/600);ny=math.ceil((north-south)*110700/600)
    points=[(y,x,south+(north-south)*y/ny,west+(east-west)*x/nx) for y in range(ny+1) for x in range(nx+1)]
    def query(point):
        y,x,lat,lon=point;path=folder/f'{y}_{x}.json'
        if path.exists():return json.loads(path.read_bytes())
        url='https://api.kartaview.org/2.0/photo/?'+urllib.parse.urlencode({'lat':lat,'lng':lon,'radius':500,'zoomLevel':16,'join':'sequence'})
        for attempt in range(2):
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GTA-MUNDI-road-coverage/1.0'}),timeout=30) as response:data=json.load(response)
                if data.get('status',{}).get('httpCode')!=200:raise ValueError(str(data.get('status')))
                result={'url':url,'lat':lat,'lon':lon,'result':data.get('result',{}),'status':data.get('status')}
                path.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8');time.sleep(.25);return result
            except Exception as error:
                if attempt: return {'url':url,'error':str(error)}
                time.sleep(2)
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for value in pool.map(query,points):
            results.append(value)
            if len(results)%40==0:print('Street photo coverage',len(results),'/',len(points),flush=True)
    report={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'bbox':[west,south,east,north],'radius_m':500,
        'grid_queries':len(results),'errors':sum('error' in r for r in results),
        'nonempty_queries':sum(bool(r.get('result',{}).get('data')) for r in results),'queries':results}
    (folder/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:v for k,v in report.items() if k!='queries'},flush=True)

if __name__=='__main__':audit()
