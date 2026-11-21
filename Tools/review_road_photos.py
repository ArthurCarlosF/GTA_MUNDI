"""Download bounded public reference thumbnails and render an internal PDF review."""
import argparse,concurrent.futures,io,json,time
from pathlib import Path
from fetch_road_sources import request
from disk_guard import ROOT,check

def prepare(remaining=False,sequence=False,batch='',cached_only=False):
    suffix='_'+batch if batch else ''
    check(128*1024**2);folder=ROOT/'Data/raw/roads/extensions'/('photo_review_sequences'+suffix if sequence else 'photo_review_remaining' if remaining else 'photo_review');folder.mkdir(parents=True,exist_ok=True)
    ways={str(w['id']):w for w in json.loads((folder.parent/'osm_roads_current.json').read_bytes())['elements']}
    if sequence:photos=json.loads((folder.parent/('sequence_review_selected'+suffix+'.json')).read_text(encoding='utf-8'))
    elif remaining:
        reviewed={p['photo_id'] for p in json.loads((ROOT/'Data/references/road_photo_observations.json').read_text(encoding='utf-8'))['observations']}
        west,south,east,north=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
        photos=[p for p in json.loads((folder.parent/'kartaview_photos.json').read_text(encoding='utf-8'))
            if p['id'] not in reviewed and p['wayId'] in ways and west<=float(p['lng'])<=east and south<=float(p['lat'])<=north]
    else:photos=[p for p in json.loads((folder.parent/'photo_review_selected.json').read_text(encoding='utf-8')) if p['wayId'] in ways]
    if cached_only:
        count=0
        for p in photos:
            if not (folder/(p['id']+'.jpg')).exists():break
            count+=1
        photos=photos[:count if count==len(photos) else count//12*12]
        if not photos:print('No complete cached review page yet.');return
    def download(p):
        path=folder/(p['id']+'.jpg')
        if not path.exists():
            for attempt in range(4):
                try:
                    payload=request(p.get('imageLthUrl') or p['fileurlLTh'])
                    from PIL import Image
                    with Image.open(io.BytesIO(payload)) as picture:picture.verify()
                    temporary=path.with_suffix('.tmp');temporary.write_bytes(payload);temporary.replace(path);break
                except Exception:
                    if attempt==3:raise
                    time.sleep(2**attempt)
        return path
    with concurrent.futures.ThreadPoolExecutor(max_workers=8 if sequence else 3) as pool:paths=list(pool.map(download,photos))
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import pymupdf
    columns,rows=(4,3) if sequence else (3,2)
    per_page=columns*rows;page_width,page_height=columns*400,rows*400
    stem='partial_review' if cached_only else 'review'
    pdf=folder/(stem+'.pdf');c=canvas.Canvas(str(pdf),pagesize=(page_width,page_height));labels=[]
    for i,(p,path) in enumerate(zip(photos,paths)):
        if i and i%per_page==0:c.showPage()
        col=i%columns;row=(i%per_page)//columns;x=col*400;y=page_height-(row+1)*400
        c.drawImage(ImageReader(str(path)),x+6,y+48,width=388,height=330,preserveAspectRatio=True,anchor='c')
        name=ways[p['wayId']].get('tags',{}).get('name','Via sem nome');label=f'{i+1:02d} | photo {p["id"]} | OSM {p["wayId"]}'
        c.setFont('Helvetica',9);c.drawString(x+8,y+31,label);c.drawString(x+8,y+18,name.encode('latin1','replace').decode('latin1')[:66]);c.drawString(x+8,y+5,p['shotDate'][:10]+' | reference only')
        labels.append({'index':i+1,'photo_id':p['id'],'way_id':p['wayId'],'name':name,'lat':float(p['lat']),'lon':float(p['lng']),
            'date':p['shotDate'],'gps_accuracy_m':float(p.get('gpsAccuracy') or 0),'image_url':p.get('imageLthUrl'),'user':p.get('user'),
            'sequence_id':p['sequenceId'],'review_surface':None})
    c.save();doc=pymupdf.open(pdf)
    for i,page in enumerate(doc):page.get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(folder/f'{stem}_{i+1:02d}.png')
    (folder/('partial_labels.json' if cached_only else 'labels.json')).write_text(json.dumps(labels,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Prepared',len(labels),'references in',len(doc),'review pages',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--remaining',action='store_true');parser.add_argument('--sequence',action='store_true');parser.add_argument('--batch',default='');parser.add_argument('--cached-only',action='store_true');args=parser.parse_args();prepare(args.remaining,args.sequence,args.batch,args.cached_only)
