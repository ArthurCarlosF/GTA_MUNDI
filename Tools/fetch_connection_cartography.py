"""List only public cartographic folders linked by the official PBH archive.

No cookies, credentials or private Drive API are used. The normal public folder
HTML exposes file names/IDs; keep that source page and a human-readable index.
"""
import argparse,hashlib,json,re,urllib.request,urllib.parse
from html.parser import HTMLParser
from fetch_connection_sources import RAW,save
from disk_guard import check

class PublicRows(HTMLParser):
    def __init__(self):super().__init__();self.current=None;self.rows=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='tr' and a.get('data-id'):self.current={'id':a['data-id'],'text':[]}
        if self.current and a.get('data-id')==self.current['id'] and a.get('data-tooltip'):self.current['name']=a['data-tooltip']
    def handle_data(self,text):
        if self.current and text.strip():self.current['text'].append(text.strip())
    def handle_endtag(self,tag):
        if tag=='tr' and self.current:self.rows.append(self.current);self.current=None

class EmbeddedFiles(HTMLParser):
    def __init__(self):super().__init__();self.current=None;self.rows=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);href=a.get('href','');match=re.search('/file/d/([-_A-Za-z0-9]{20,})/',href)
        if tag=='a' and match:self.current={'id':match[1],'url':href,'text':[]}
    def handle_data(self,text):
        if self.current and text.strip():self.current['text'].append(text.strip())
    def handle_endtag(self,tag):
        if tag=='a' and self.current:
            name=' '.join(self.current['text'])
            if re.fullmatch(r'MD[ST]_\d{4}\.xyz',name):self.current['name']=name;self.rows.append(self.current)
            self.current=None

def folder(label,identity):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,40}',label) or not re.fullmatch('[-_a-zA-Z0-9]{20,}',identity):raise ValueError('Invalid public folder identifier')
    target=RAW/'bhgeo_public_folders';target.mkdir(exist_ok=True);url='https://drive.google.com/drive/folders/'+identity
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as response:data=response.read(10*1024**2)
    check(len(data)*2);(target/(label+'.html')).write_bytes(data);parser=PublicRows();parser.feed(data.decode('utf-8','replace'))
    for row in parser.rows:
        row['kind']='folder' if row.get('name','').endswith(' Shared folder') else 'file'
        row['name']=row.get('name','').removesuffix(' Shared folder')
    report={'official_archive':'https://prefeitura.pbh.gov.br/bhgeo/acervo-cartografico','url':url,'sha256':hashlib.sha256(data).hexdigest(),'entries':parser.rows,
        'note':'Normal public listing only. Empty/error responses are not evidence that the source has no data.'}
    save(target/(label+'.json'),report)
    for r in parser.rows:print(r,flush=True)

def embedded(label,identity):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,40}',label) or not re.fullmatch('[-_a-zA-Z0-9]{20,}',identity):raise ValueError('Invalid public folder identifier')
    target=RAW/'bhgeo_public_folders';target.mkdir(exist_ok=True);url='https://drive.google.com/embeddedfolderview?id='+identity
    with urllib.request.urlopen(url,timeout=45) as response:data=response.read(10*1024**2)
    check(len(data)*2);(target/(label+'_embedded.html')).write_bytes(data)
    parser=EmbeddedFiles();parser.feed(data.decode('utf-8','replace'))
    if len({r['name'] for r in parser.rows})!=len(parser.rows):raise ValueError('Duplicate public XYZ filename needs review')
    save(target/(label+'_complete.json'),{'official_archive':'https://prefeitura.pbh.gov.br/bhgeo/acervo-cartografico','url':url,
        'sha256':hashlib.sha256(data).hexdigest(),'entries':parser.rows,'note':'Complete normally embedded public folder listing, not the fifty-row desktop preview.'})
    print(label,'public XYZ entries',len(parser.rows),flush=True)

def xyz(label,name):
    import numpy as np
    index=json.loads((RAW/'bhgeo_public_folders'/(label+'_complete.json')).read_bytes())
    entry=next(r for r in index['entries'] if r['name']==name)
    if not re.fullmatch(r'MD[ST]_\d{4}\.xyz',name):raise ValueError('Unexpected XYZ file name')
    destination=RAW/'lidar2015'/name;destination.parent.mkdir(exist_ok=True)
    meta=destination.with_suffix('.json')
    if destination.exists() and meta.exists():
        info=json.loads(meta.read_bytes())
        if info['public_file_id']==entry['id'] and hashlib.sha256(destination.read_bytes()).hexdigest()==info['sha256']:return info
    check(512*1024**2);url='https://drive.usercontent.google.com/download?id='+entry['id']+'&export=download';temp=destination.with_suffix('.partial')
    response=urllib.request.urlopen(url,timeout=90);prefix=response.read(1024);confirmed=False
    if prefix.lstrip().startswith(b'<'):
        html=prefix+response.read(1024**2);response.close()
        (RAW/'bhgeo_public_folders'/(name+'.download_response.html')).write_bytes(html)
        class DownloadForm(HTMLParser):
            def __init__(self):super().__init__();self.active=False;self.fields={};self.action=None
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='form' and a.get('id')=='download-form':self.active=True;self.action=a.get('action')
                if self.active and tag=='input' and a.get('name') in ('id','export','confirm','uuid'):self.fields[a['name']]=a.get('value','')
            def handle_endtag(self,tag):
                if tag=='form':self.active=False
        form=DownloadForm();form.feed(html.decode('utf-8','replace'))
        if form.action!='https://drive.usercontent.google.com/download' or form.fields.get('id')!=entry['id'] or form.fields.get('export')!='download':
            raise ValueError('Public file requires access or has a service restriction; no data accepted')
        # Follow the normal public Download-anyway form for this official numeric
        # data file. Never follow sign-in, quota workarounds, arbitrary form URLs
        # or scripts. Parse coordinates only; nothing downloaded is executed.
        response=urllib.request.urlopen(form.action+'?'+urllib.parse.urlencode(form.fields),timeout=90)
        prefix=response.read(1024);confirmed=True
        if prefix.lstrip().startswith(b'<'):response.close();raise ValueError('Public confirmation did not deliver coordinate data')
    length=response.headers.get('Content-Length')
    reuse=temp.exists() and length and temp.stat().st_size==int(length)
    with response,temp.open('ab' if reuse else 'wb') as out:
        try:tuple(map(float,prefix.splitlines()[0].split()))
        except ValueError:raise ValueError('Public download is not XYZ numeric data')
        if reuse:size=temp.stat().st_size
        else:
            out.write(prefix);size=len(prefix)
            while chunk:=response.read(1024**2):
                check(len(chunk)*3);size+=len(chunk)
                if size>512*1024**2:raise ValueError('Single public XYZ exceeded bounded 512 MiB download')
                out.write(chunk)
    points=np.loadtxt(temp)
    if points.ndim!=2 or not 3<=points.shape[1]<=8 or not np.isfinite(points[:,:3]).all():raise ValueError('Invalid XYZ coordinates')
    extra_columns=points.shape[1]-3;points=points[:,:3]
    temp.replace(destination)
    info={'name':name,'public_file_id':entry['id'],'source_folder':index['url'],'download':url,'bytes':size,
        'sha256':hashlib.sha256(destination.read_bytes()).hexdigest(),'points':len(points),'bounds_min':points.min(axis=0).tolist(),
        'bounds_max':points.max(axis=0).tolist(),'extra_uninterpreted_columns':extra_columns,'public_large_file_confirmation':confirmed,
        'crs':'SIRGAS2000 UTM23S per official map key; municipal altitude, vertical conversion separately estimated'}
    save(meta,info);print(name,len(points),'points',round(size/1024**2,2),'MiB',info['bounds_min'][:2],info['bounds_max'][:2],flush=True);return info

def region_lidar(label):
    import concurrent.futures,time
    from shapely.geometry import box
    from shapely.ops import transform
    from road_model import PROJECT
    world=json.loads((RAW.parents[1]/'generated/world.json').read_bytes())
    bounds=transform(PROJECT.transform,box(*world['bbox'])).buffer(80)
    index=json.loads((RAW/'bhgeo_public_folders'/(label+'_complete.json')).read_bytes());selected=[]
    for row in index['entries']:
        code=re.search(r'_(\d{2})(\d{2})\.xyz$',row['name']);column,line=map(int,code.groups())
        # Articulation is 1200 x 1000 m in SIRGAS2000 UTM23S. Verified against
        # the public map key and coordinates of files 4243/4545; validate every
        # downloaded tile too, rather than trusting an unchecked naming rule.
        cell=box(548400+(column-1)*1200,7746000+line*1000,548400+column*1200,7747000+line*1000)
        if bounds.intersects(cell):selected.append((row['name'],cell))
    print('Bounded XYZ selection',label,len(selected),'of',len(index['entries']),flush=True)
    def fetch(entry):
        name,cell=entry
        for attempt in range(3):
            try:
                result=xyz(label,name);lo,hi=result['bounds_min'],result['bounds_max']
                # Published MDT_4648 includes a sub-metre sheet-edge overlap
                # (0.85 m); retain that source overlap, reject wrong map sheets.
                if not cell.buffer(2).covers(box(lo[0],lo[1],hi[0],hi[1])):raise ValueError('XYZ coordinates do not match the verified articulation grid')
                return result
            except Exception:
                if attempt==2:raise
                time.sleep(2**attempt)
    output=[];errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(fetch,entry):entry[0] for entry in selected}
        for future in concurrent.futures.as_completed(jobs):
            name=jobs[future]
            try:output.append(future.result())
            except Exception as error:errors.append({'file':name,'error':str(error)});print('SOURCE ERROR',name,str(error),flush=True)
            save(RAW/'lidar2015'/(label+'_region_manifest.json'),{'bbox':world['bbox'],'source_folder':index['url'],
                'complete_folder_items':len(index['entries']),'selected_files':len(selected),'files':sorted(output,key=lambda r:r['name']),'errors':errors,
                'note':'Only verified map sheets intersecting current region plus80 m; original2015 municipal point data, not present-day survey.'})
    if errors:raise RuntimeError('Incomplete source downloads; retained successful files for retry')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('label');p.add_argument('folder_id',nargs='?');p.add_argument('--embedded',action='store_true');p.add_argument('--xyz');p.add_argument('--region-lidar',action='store_true');args=p.parse_args()
    if args.region_lidar:region_lidar(args.label)
    elif args.xyz:xyz(args.label,args.xyz)
    elif args.embedded:embedded(args.label,args.folder_id)
    else:folder(args.label,args.folder_id)
