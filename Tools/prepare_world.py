"""Compile real OSM+Copernicus into bounded runtime tiles, in local ENU meters.
Requires project-local rasterio, scipy, shapely and pyproj; never global installs.
"""
import sys,json,math,hashlib,xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Dependencies/python'))
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.merge import merge
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import Polygon,LineString,box
from shapely.ops import polygonize,unary_union
from shapely import constrained_delaunay_triangles
from disk_guard import check,ROOT

STEP=.005;N=32
SOUTH,WEST,NORTH,EAST=-20.045,-44.095,-19.93,-43.99
if (ROOT/'Data/osm_provenance.json').exists():
    WEST,SOUTH,EAST,NORTH=json.loads((ROOT/'Data/osm_provenance.json').read_text(encoding='utf-8'))['bbox']
def key(lat,lon):return math.floor(lat/STEP),math.floor(lon/STEP)
def ecef(lat,lon,h):
    t=np.radians(lat);l=np.radians(lon);a=6378137.;f=1/298.257223563;e2=f*(2-f);v=a/np.sqrt(1-e2*np.sin(t)**2)
    return np.array([(v+h)*np.cos(t)*np.cos(l),(v+h)*np.cos(t)*np.sin(l),(v*(1-e2)+h)*np.sin(t)])
class Frame:
 def __init__(self,lat,lon,h):
    t=math.radians(lat);l=math.radians(lon);self.origin=ecef(lat,lon,h)
    self.basis=np.array([[-math.sin(l),math.cos(l),0],[-math.sin(t)*math.cos(l),-math.sin(t)*math.sin(l),math.cos(t)],[math.cos(t)*math.cos(l),math.cos(t)*math.sin(l),math.sin(t)]])
 def local(self,lat,lon,h):return (self.basis@(ecef(lat,lon,h).T-self.origin).T).T if np.ndim(lat)>0 else self.basis@(ecef(lat,lon,h)-self.origin)
class Elevation:
 def __init__(self):
    self.grids=[]
    files=list((ROOT/'Data/raw/dem').glob('Copernicus*.tif'))
    sources=[rasterio.open(p) for p in files]
    data,transform=merge(sources,bounds=(WEST-.1,SOUTH-.1,EAST+.1,NORTH+.1),nodata=np.nan)
    self.grids.append(('DSM',transform,data[0]))
    for source in sources:source.close()
    for p in (ROOT/'Data/raw/dem').glob('us_nga*.tif'):
        with rasterio.open(p) as dataset:
            window=from_bounds(WEST-.1,SOUTH-.1,EAST+.1,NORTH+.1,dataset.transform).round_offsets().round_lengths()
            data=dataset.read(1,window=window,boundless=True,fill_value=np.nan)
            self.grids.append((p.name,dataset.window_transform(window),data))
 def sample_grid(self,name,lat,lon):
    for n,transform,data in self.grids:
        if name not in n:continue
        col,row=(~transform)*(lon,lat);col-=.5;row-=.5
        x=int(math.floor(col));y=int(math.floor(row))
        if 0<=y<data.shape[0]-1 and 0<=x<data.shape[1]-1:
            dx=col-x;dy=row-y;v=data[y:y+2,x:x+2]
            if np.all(np.isfinite(v)) and np.all(v>-1000):return float(v[0,0]*(1-dx)*(1-dy)+v[0,1]*dx*(1-dy)+v[1,0]*(1-dx)*dy+v[1,1]*dx*dy)
    raise ValueError(f'No DEM coverage for {lat},{lon}: {name}')
 @lru_cache(maxsize=300000)
 def height(self,lat,lon):
    return self.sample_grid('DSM',lat,lon)+self.sample_grid('us_nga',lat,lon)

def parse_osm(path):
    tree=ET.parse(path);nodes={e.get('id'):(float(e.get('lat')),float(e.get('lon'))) for e in tree.findall('node')}
    ways={e.get('id'):e for e in tree.findall('way')};features=[];landmarks=[];warnings=[];relation_members=set()
    def tags(e):return {t.get('k'):t.get('v') for t in e.findall('tag')}
    def points(w):return [nodes[n.get('ref')] for n in w.findall('nd') if n.get('ref') in nodes]
    for relation in tree.findall('relation'):
        t=tags(relation)
        if t.get('type')!='multipolygon' or not ('building' in t or 'landuse' in t or t.get('natural')=='water'):continue
        outer=[];inner=[]
        for member in relation.findall('member'):
            w=ways.get(member.get('ref')) if member.get('type')=='way' else None
            if w is None:continue
            p=points(w)
            if len(p)<2:continue
            (inner if member.get('role')=='inner' else outer).append(LineString([(lon,lat) for lat,lon in p]))
            if 'building' in t:relation_members.add(w.get('id'))
        rings=list(polygonize(unary_union(outer))) if outer else []
        holes=unary_union(list(polygonize(unary_union(inner)))) if inner else None
        for i,poly in enumerate(rings):
            if holes is not None:poly=poly.difference(holes)
            features.append({'id':'relation:'+relation.get('id')+':'+str(i),'tags':t,'geometry':poly})
    for identity,w in ways.items():
        t=tags(w);p=points(w)
        if len(p)<2:continue
        xy=[(lon,lat) for lat,lon in p]
        if 'highway' in t or 'waterway' in t:features.append({'id':'way:'+identity,'tags':t,'geometry':LineString(xy)})
        elif len(p)>=4 and p[0]==p[-1] and identity not in relation_members and any(k in t for k in ('building','landuse','leisure','natural')):
            poly=Polygon(xy)
            if not poly.is_valid:poly=poly.buffer(0)
            if not poly.is_empty:features.append({'id':'way:'+identity,'tags':t,'geometry':poly})
        if t.get('name') and (t.get('shop')=='mall' or t.get('place')):
            landmarks.append({'id':'way:'+identity,'name':t['name'],'lat':sum(p[0] for p in p)/len(p),'lon':sum(p[1] for p in p)/len(p)})
    for e in tree.findall('node'):
        t=tags(e)
        if t.get('place') and t.get('name'):landmarks.append({'id':'node:'+e.get('id'),'name':t['name'],'lat':float(e.get('lat')),'lon':float(e.get('lon'))})
    return features,landmarks,warnings

def height_of_building(tags):
    try:return min(300,max(2,float(tags['height'].lower().replace('m','').strip()))),False
    except (ValueError,KeyError):
        try:return min(100,max(1,float(tags['building:levels'])))*3,True
        except (ValueError,KeyError):return (12 if tags.get('building') in ('industrial','warehouse','retail') else 7),True
def road_width(tags):
    try:return max(1,min(40,float(tags['width'].replace('m','').strip())))
    except (ValueError,KeyError):
        try:return max(3,min(30,float(tags['lanes'])*3.2))
        except (ValueError,KeyError):return {'motorway':10,'trunk':9,'primary':8,'secondary':7,'tertiary':7,'residential':6,'service':4,'footway':1.8,'path':1.5,'steps':1.8,'cycleway':2.5}.get(tags.get('highway'),5)

def compile_world():
    check(2*1024**3);elevation=Elevation();features,landmarks,warnings=parse_osm(ROOT/'Data/raw/industrial_barreiro.osm')
    bounds=box(WEST,SOUTH,EAST,NORTH);tile_features={};roads=[]
    for feature in features:
        g=feature['geometry'];t=feature['tags']
        if not g.intersects(bounds):continue
        if 'highway' in t and t.get('highway') not in ('proposed','construction'):
            coords=list(g.coords)
            for a,b in zip(coords,coords[1:]):
                distance=math.hypot((b[0]-a[0])*104600,(b[1]-a[1])*110700);steps=max(1,math.ceil(distance/6))
                for i in range(steps+1):
                    u=i/steps;lon=a[0]+(b[0]-a[0])*u;lat=a[1]+(b[1]-a[1])*u
                    if bounds.contains(__import__('shapely').geometry.Point(lon,lat)):
                        roads.append([lon,lat,elevation.height(lat,lon),road_width(t)])
        w,s,e,n=g.bounds
        if 'building' in t:
            center=g.representative_point();ids=[key(center.y,center.x)]
        else:
            a=key(s,w);b=key(n,e);ids=[(y,x) for y in range(a[0],b[0]+1) for x in range(a[1],b[1]+1)]
        for k in ids:tile_features.setdefault(k,[]).append(feature)
    road_array=np.asarray(roads);tree=cKDTree(road_array[:,:2]*[104600,110700]) if roads else None
    @lru_cache(maxsize=300000)
    def terrain(lat,lon):
        h=elevation.height(lat,lon)
        if tree:
            d,i=tree.query([lon*104600,lat*110700]);r=road_array[i];weight=max(0,min(1,(r[3]*.5+4-d)/4))
            h=h*(1-weight)+r[2]*weight
        return h
    # Start on an actual road near Cidade Industrial, not inside a building centroid.
    target=np.array([-44.0260789,-19.9559842]);distance=np.linalg.norm((road_array[:,:2]-target)*[104600,110700],axis=1);spawn=road_array[int(np.argmin(distance))]
    spawn_geo=[float(spawn[1]),float(spawn[0]),terrain(float(spawn[1]),float(spawn[0]))]
    base=Frame(*spawn_geo);generated=ROOT/'Data/generated/tiles';generated.mkdir(parents=True,exist_ok=True)
    a=key(SOUTH,WEST);b=key(NORTH-1e-10,EAST-1e-10);manifest=[];building_count=road_count=0
    for y in range(a[0],b[0]+1):
     for x in range(a[1],b[1]+1):
        k=(y,x);s=y*STEP;w=x*STEP;anchor=[s+STEP*.5,w+STEP*.5,terrain(s+STEP*.5,w+STEP*.5)];frame=Frame(*anchor)
        content={'id':f'{y}_{x}','anchor':anchor,'sections':[],'buildings':[]}
        vertices=[];indices=[]
        for iy in range(N+1):
         for ix in range(N+1):
            lat=(y*N+iy)*(STEP/N);lon=(x*N+ix)*(STEP/N)
            p=frame.local(lat,lon,terrain(lat,lon));vertices.append([round(float(v),5) for v in p])
        for iy in range(N):
         for ix in range(N):
            q=iy*(N+1)+ix;indices.extend([q,q+N+1,q+1,q+1,q+N+1,q+N+2])
        content['sections'].append({'vertices':vertices,'indices':indices,'color':[73,92,63],'kind':'terrain'})
        road_vertices=[];road_indices=[];water_vertices=[];water_indices=[];green_vertices=[];green_indices=[]
        def surface(poly,verts,inds,lift):
            if poly.is_empty:return
            for part in getattr(poly,'geoms',[poly]):
                if not isinstance(part,Polygon):continue
                for triangle in constrained_delaunay_triangles(part).geoms:
                    start=len(verts)
                    for lon,lat in list(triangle.exterior.coords)[:3]:verts.append(frame.local(lat,lon,terrain(lat,lon)+lift).tolist())
                    inds.extend([start,start+2,start+1])
        tile_box=box(w,s,w+STEP,s+STEP)
        for feature in tile_features.get(k,[]):
            t=feature['tags'];g=feature['geometry']
            if 'building' in t and t['building']!='no':
                if g.geom_type!='Polygon':continue
                height,estimated=height_of_building(t);v=[];ix=[];base_h=min(terrain(lat,lon) for lon,lat in g.exterior.coords)
                for triangle in constrained_delaunay_triangles(g).geoms:
                    start=len(v)
                    for lon,lat in list(triangle.exterior.coords)[:3]:v.append(frame.local(lat,lon,base_h+height).tolist())
                    ix.extend([start,start+2,start+1])
                for ring in [g.exterior,*g.interiors]:
                    coords=list(ring.coords)
                    for p,q in zip(coords,coords[1:]):
                        start=len(v)
                        for (lon,lat),h in ((p,base_h-1),(q,base_h-1),(p,base_h+height),(q,base_h+height)):v.append(frame.local(lat,lon,h).tolist())
                        ix.extend([start,start+2,start+1,start+1,start+2,start+3])
                tint=int(hashlib.sha256(feature['id'].encode()).hexdigest()[:4],16)
                content['buildings'].append({'id':feature['id'],'name':t.get('name',''),'vertices':v,'indices':ix,'height_estimated':estimated,'color':[125+tint%60,119+tint%45,104+tint%40]});building_count+=1
            elif 'highway' in t and t.get('highway') not in ('proposed','construction'):
                # Work in metric projected coordinates for widths; subdivide long segments before buffering.
                metric=LineString([(lon*104600,lat*110700) for lon,lat in g.coords]);width=road_width(t)
                coords=list(metric.coords)
                for p,q in zip(coords,coords[1:]):
                    length=math.dist(p,q);steps=max(1,math.ceil(length/12))
                    for i in range(steps):
                        p0=np.array(p)+(np.array(q)-p)*i/steps;p1=np.array(p)+(np.array(q)-p)*(i+1)/steps
                        if math.dist(p0,p1)<.01:continue
                        poly=LineString([p0,p1]).buffer(width/2,cap_style='square',join_style='mitre')
                        poly=Polygon([(xx/104600,yy/110700) for xx,yy in poly.exterior.coords]).intersection(tile_box)
                        surface(poly,road_vertices,road_indices,.18)
                road_count+=1
            elif 'waterway' in t:
                metric=LineString([(lon*104600,lat*110700) for lon,lat in g.coords]).buffer(2)
                poly=Polygon([(xx/104600,yy/110700) for xx,yy in metric.exterior.coords]).intersection(tile_box);surface(poly,water_vertices,water_indices,.25)
            elif t.get('natural')=='water':surface(g.intersection(tile_box),water_vertices,water_indices,.25)
            elif t.get('landuse') in ('grass','forest','meadow','recreation_ground') or t.get('leisure') in ('park','garden') or t.get('natural') in ('wood','grassland'):
                surface(g.intersection(tile_box),green_vertices,green_indices,.05)
        for kind,v,i,c in [('roads',road_vertices,road_indices,[48,51,55]),('water',water_vertices,water_indices,[41,98,126]),('green',green_vertices,green_indices,[43,85,49])]:
            if v:content['sections'].append({'kind':kind,'vertices':v,'indices':i,'color':c})
        data=json.dumps(content,separators=(',',':'),allow_nan=False);check(len(data)*3);path=generated/(content['id']+'.json');path.write_text(data,encoding='utf-8')
        center=base.local(*anchor);manifest.append({'id':content['id'],'anchor':anchor,'center':center.tolist(),'file':'tiles/'+path.name,'bytes':len(data.encode())})
     print('Compiled latitude row',y,'tiles',len(manifest),flush=True)
    for item in landmarks:item['height_ellipsoid_m']=terrain(item['lat'],item['lon']) if bounds.contains(__import__('shapely').geometry.Point(item['lon'],item['lat'])) else None
    output={'version':1,'tile_degrees':STEP,'spawn':spawn_geo,'bbox':[WEST,SOUTH,EAST,NORTH],'region':'Cidade Industrial / Lindéia / Barreiro / Tirol / Jatobá','attribution':'© OpenStreetMap contributors | Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018','tiles':manifest,'landmarks':landmarks,'stats':{'buildings':building_count,'road_tile_features':road_count,'tiles':len(manifest)},'limitations':['OSM mapping completeness varies','Building heights estimated when absent','DSM includes vegetation and structures','No photographic facade assets','Road widths estimated when absent']}
    (ROOT/'Data/generated/world.json').write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding='utf-8')
    (ROOT/'Config/start_location.json').write_text(json.dumps({'configured':True,'latitude':spawn_geo[0],'longitude':spawn_geo[1],'altitude_ellipsoid_m':spawn_geo[2],'radius_m':10000,'stream_radius_m':1100,'spawn_description':'Actual mapped road nearest OSM Cidade Industrial place label; regional spawn chosen for the requested area, not a user street address'},indent=2),encoding='utf-8')
    print(output['stats'],flush=True)
if __name__=='__main__':
    compile_world()
    from refine_spawn import refine
    refine()
