"""Bounded public PBH 2015 point-cloud cache and conservative elevation queries.

All global projected coordinates/heights remain float64. The optional fourth
source column is preserved in raw XYZ but not interpreted as colour or class.
Ground points are not bridge floors; surface echoes are not certified decks.
"""
import argparse,json,hashlib,sys
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np,rasterio,shapely
from scipy.spatial import cKDTree
from shapely.geometry import shape,LineString,box,Point
from shapely.ops import transform
from shapely.strtree import STRtree
from connection_model import PROJECT,UNPROJECT
from fetch_connection_sources import RAW,save
from disk_guard import check
FOLDER=RAW/'lidar_cache'

def prepare(kind):
    check(2*1024**3);FOLDER.mkdir(exist_ok=True)
    label='ground_mdt_2015' if kind=='MDT' else 'surface_mds_2015'
    source=json.loads((RAW/'lidar2015'/(label+'_region_manifest.json')).read_bytes())
    if source['errors'] or len(source['files'])!=source['selected_files']:raise ValueError('Point source is incomplete; retain/retry missing public files before indexing')
    inventory=json.loads((RAW/'inventory.json').read_bytes());geometries=[]
    for r in inventory['connections']:
        if r['kind']!='path':geometries.append(transform(PROJECT.transform,LineString(r['geometry'])))
    for r in inventory['unmatched_municipal']:geometries.append(transform(PROJECT.transform,shape(r['geometry'])))
    tree=STRtree(geometries);region=transform(PROJECT.transform,box(*source['bbox'])).buffer(100)
    key=hashlib.sha256((json.dumps(inventory,sort_keys=True)+kind+'point-cache-v1').encode()).hexdigest();entries=[]
    for i,entry in enumerate(source['files']):
        raw=RAW/'lidar2015'/entry['name'];path=FOLDER/(entry['name']+'.npy');info=path.with_suffix('.json')
        cached=json.loads(info.read_bytes()) if info.exists() else {}
        compatible=not cached.get('filter_method') or 'expanded-file-query v2' in cached['filter_method']
        if path.exists() and compatible and cached.get('source_sha256')==entry['sha256'] and cached.get('selection_key')==key:
            entries.append(cached);continue
        if hashlib.sha256(raw.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Source XYZ differs from downloaded hash')
        points=np.loadtxt(raw,usecols=(0,1,2),ndmin=2,dtype=np.float64);parts=[]
        if kind=='MDS':
            # Retain conservative structure envelopes rather than constructing
            # a GEOS Point for every one of hundreds of millions of laser hits.
            # Exact local strip filtering still happens in surface(). Earlier
            # exact-distance caches are also valid for these <=4 m queries.
            lo=points[:,:2].min(axis=0);hi=points[:,:2].max(axis=0)
            candidates=tree.query(box(lo[0]-7,lo[1]-7,hi[0]+7,hi[1]+7))
            envelopes=[geometries[j].bounds for j in candidates];west,south,east,north=region.bounds
            for start in range(0,len(points),200000):
                chunk=points[start:start+200000];x,y=chunk[:,0],chunk[:,1]
                valid=(x>=west)&(x<=east)&(y>=south)&(y<=north);selected=np.zeros(len(chunk),dtype=bool)
                for a,b,c,d in envelopes:selected|=(x>=a-7)&(x<=c+7)&(y>=b-7)&(y<=d+7)
                parts.append(chunk[selected&valid])
            selected=np.concatenate(parts) if parts else np.empty((0,3))
        else:selected=points
        check(selected.nbytes*2);temp=path.with_suffix('.npy.tmp')
        with temp.open('wb') as out:np.save(out,selected,allow_pickle=False)
        temp.replace(path)
        record={'file':str(path.relative_to(ROOT)),'name':entry['name'],'source_sha256':entry['sha256'],'selection_key':key,
            'source_points':len(points),'points':len(selected),'bounds_min':entry['bounds_min'],'bounds_max':entry['bounds_max'],
            'filter_method':'Conservative expanded structure envelopes, expanded-file-query v2; exact local elevation query follows'}
        save(info,record);entries.append(record)
        print(kind,i+1,'/',len(source['files']),entry['name'],len(selected),'retained points',flush=True)
    save(FOLDER/(kind+'_index.json'),{'kind':kind,'bbox':source['bbox'],'entries':entries,
        'scope':'Original MDT ground points; MDS surface echoes retained in conservative envelopes of mapped/municipal structures, with exact local strip queries;2015 source, no present-day claim',
        'source_folder':source['source_folder'],'selection_key':key})

class Lidar:
    def __init__(self):
        self.indices={}
        for kind in ('MDT','MDS'):
            p=FOLDER/(kind+'_index.json')
            if p.exists():self.indices[kind]=json.loads(p.read_bytes())
        self.geoid=rasterio.open(ROOT/'Data/raw/dem/us_nga_egm08_25.tif')
    @lru_cache(maxsize=12)
    def cloud(self,name):
        p=np.load(ROOT/'Data/raw/connections/lidar_cache'/(name+'.npy'),mmap_mode='r',allow_pickle=False)
        return p,cKDTree(p[:,:2]) if len(p) else None
    def geoid_height(self,x,y):
        lon,lat=UNPROJECT.transform(x,y);return float(next(self.geoid.sample([(lon,lat)]))[0])
    def near(self,kind,x,y,radius):
        parts=[];files=[]
        for e in self.indices.get(kind,{}).get('entries',[]):
            lo,hi=e['bounds_min'],e['bounds_max']
            if not lo[0]-radius<=x<=hi[0]+radius or not lo[1]-radius<=y<=hi[1]+radius:continue
            points,tree=self.cloud(e['name'])
            if tree is None:continue
            ids=tree.query_ball_point((x,y),radius)
            if ids:parts.append(np.asarray(points[ids]));files.append(e['name'])
        return (np.concatenate(parts) if parts else np.empty((0,3))),files
    def ground(self,x,y):
        points,files=self.near('MDT',x,y,8)
        if len(points)<6:return None
        distances=np.linalg.norm(points[:,:2]-(x,y),axis=1);order=np.argsort(distances)[:32];points=points[order];distances=distances[order]
        if distances[0]>4:return None
        matrix=np.column_stack((points[:,:2]-(x,y),np.ones(len(points))));weights=1/(distances+.5)
        coef=np.linalg.lstsq(matrix*weights[:,None],points[:,2]*weights,rcond=None)[0];residual=points[:,2]-matrix@coef
        rms=float(np.sqrt(np.mean(residual**2)))
        if rms>.4 or np.linalg.norm(coef[:2])>.8:return None
        height=float(coef[2])+self.geoid_height(x,y)
        return {'height_m':height,'municipal_altitude_m':float(coef[2]),'files':files,'points':len(points),'rms_m':rms,
            'nearest_m':float(distances[0]),'year':2015,'estimated_vertical_datum_conversion':True,'meaning':'Ground, not deck'}
    def surface(self,x,y,tangent,width):
        points,files=self.near('MDS',x,y,4)
        if len(points)<12:return None
        t=np.asarray(tangent,float);t=t/np.linalg.norm(t);n=np.array((-t[1],t[0]));offset=points[:,:2]-(x,y)
        along=offset@t;lateral=offset@n;valid=(abs(along)<=3)&(abs(lateral)<=min(1.5,max(.35,width*.3)))
        points=points[valid];along=along[valid];lateral=lateral[valid]
        if len(points)<10 or np.ptp(along)<2:return None
        # Lower robust part of the surface return removes most cars and rails.
        # A roofed span still returns roof: that semantic must come from photos.
        q15,q55=np.percentile(points[:,2],[15,55]);mask=(points[:,2]>=q15-.25)&(points[:,2]<=q55+.1)
        if mask.sum()<6:return None
        matrix=np.column_stack((along[mask],lateral[mask],np.ones(mask.sum())));z=points[mask,2]
        coef=np.linalg.lstsq(matrix,z,rcond=None)[0];residual=z-matrix@coef;rms=float(np.sqrt(np.mean(residual**2)))
        if rms>.35 or abs(coef[0])>.25 or abs(coef[1])>.25:return None
        return {'height_m':float(coef[2])+self.geoid_height(x,y),'files':files,'points':int(mask.sum()),'rms_m':rms,
            'year':2015,'estimated_vertical_datum_conversion':True,'meaning':'Candidate surface echo, not a certified deck or roof interpretation'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('kind',choices=('MDT','MDS'));args=p.parse_args();prepare(args.kind)
