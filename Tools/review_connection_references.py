"""Select bounded historic photographs near structures for explicit visual review."""
import concurrent.futures,io,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
from shapely.geometry import Point,LineString
from shapely.ops import transform
from road_model import PROJECT
from fetch_road_sources import request
from fetch_connection_sources import RAW,save
from disk_guard import check
from PIL import Image,ImageDraw

def prepare():
    check(256*1024**2);folder=RAW/'photo_review';folder.mkdir(exist_ok=True)
    records=json.loads((RAW/'inventory.json').read_bytes())['connections'];photos=json.loads((ROOT/'Data/raw/roads/extensions/sequence_frames.json').read_bytes())
    points=[Point(*PROJECT.transform(float(p['lng']),float(p['lat']))) for p in photos]
    from shapely.strtree import STRtree
    tree=STRtree(points);selected={}
    for r in records:
        if r['kind']=='path':continue
        line=transform(PROJECT.transform,LineString(r['geometry']));center=line.interpolate(.5,normalized=True)
        candidates=list(tree.query(line,predicate='dwithin',distance=35))
        candidates.sort(key=lambda i:(str(photos[i].get('wayId'))!=r['id'].split(':')[1],points[i].distance(center)))
        chosen=[]
        for i in candidates:
            p=photos[i]
            if any(points[i].distance(points[j])<12 for j in chosen):continue
            chosen.append(i)
            item=selected.setdefault(p['id'],{'photo':p,'matches':[]});item['matches'].append(r['id'])
            if len(chosen)==2:break
    selected=list(selected.values())
    def fetch(item):
        p=item['photo'];path=folder/(p['id']+'.jpg')
        if not path.exists():
            cache=next((d/(p['id']+'.jpg') for d in (ROOT/'Data/raw/roads/extensions').glob('photo_review*') if (d/(p['id']+'.jpg')).exists()),None)
            if cache:path.write_bytes(cache.read_bytes())
            else:
                url=p.get('imageLthUrl') or p['fileurlLTh']
                for attempt in range(3):
                    try:
                        data=request(url)
                        with Image.open(io.BytesIO(data)) as im:im.verify()
                        path.write_bytes(data);break
                    except Exception:
                        if attempt==2:raise
                        time.sleep(2**attempt)
        return {'photo_id':p['id'],'matches':item['matches'],'date':p.get('shotDate'),'lat':p['lat'],'lon':p['lng'],
            'url':p.get('imageLthUrl') or p['fileurlLTh'],'source_way':p.get('wayId'),'file':str(path.relative_to(ROOT)),
            'reviewed':False,'note':'Proximity candidate only; photo may look away or show a different level.'}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:labels=list(pool.map(fetch,selected))
    for offset in range(0,len(labels),12):
        canvas=Image.new('RGB',(1600,1080),'#20252c');draw=ImageDraw.Draw(canvas)
        for i,label in enumerate(labels[offset:offset+12]):
            x=(i%4)*400;y=(i//4)*360
            with Image.open(ROOT/label['file']) as im:
                im=im.convert('RGB');im.thumbnail((396,294));canvas.paste(im,(x+(400-im.width)//2,y+40))
            draw.text((x+6,y+4),str(offset+i+1)+' | '+label['photo_id'],fill='white')
            draw.text((x+6,y+20),','.join(label['matches'])[:58],fill='white')
            draw.text((x+6,y+340),str(label['date'])[:10]+' | historical reference',fill='white')
        canvas.save(folder/('page_'+str(offset//12+1).zfill(2)+'.png'))
    save(RAW/'photo_candidates.json',{'labels':labels,'covered_connections':len({i for p in labels for i in p['matches']}),
        'attribution':'Grab/KartaView contributors CC BY-SA4.0; reference only, no game textures'})
    print('Photo candidates',len(labels),'near',len({i for p in labels for i in p['matches']}),'connections; no automatic visual acceptance',flush=True)
if __name__=='__main__':prepare()
