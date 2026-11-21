"""Additional surveyed curb geometry, current OSM, and municipal directed roads."""
import csv,json,math
from pathlib import Path
from collections import defaultdict
from shapely import from_wkt
from shapely.geometry import LineString,shape
from shapely.ops import transform
from shapely.strtree import STRtree
from road_model import ROOT,PROJECT,UNPROJECT,normalize_name,SurveyIndex

RAW=ROOT/'Data/raw/roads/extensions'
csv.field_size_limit(20*1024*1024)
def rows(name):
    with (RAW/(name+'.csv')).open(encoding='utf-8-sig',newline='') as stream:
        yield from csv.DictReader(stream,delimiter=';')

def current_roads():
    path=RAW/'osm_roads_current.json'
    if not path.exists():return None
    output=[]
    for way in json.loads(path.read_bytes())['elements']:
        coordinates=[(p['lon'],p['lat']) for p in way.get('geometry',[]) if p and 'lat' in p and 'lon' in p]
        if len(coordinates)<2:continue
        output.append({'id':'way:'+str(way['id']),'tags':way.get('tags',{}),'geometry':LineString(coordinates),'nodes':way.get('nodes',[])})
    return output

class ExtensionIndex:
    def __init__(self):
        region=SurveyIndex.region();self.curbs=[];self.curb_sources=[];self.medians=[]
        self.flow=[];self.flow_records=[];self.speed_points=[]
        for r in rows('meio-fio-quadra'):
            if r['IND_MEIO_FIO']!='S':continue
            g=from_wkt(r['GEOMETRIA'])
            if g.intersects(region):self.curbs.append(g);self.curb_sources.append({'provider':'PBH mapped curb','source_id':r['ID_MFQ'],'surface':None})
        for f in json.loads((ROOT/'Data/raw/roads/cg_edges.geojson').read_text(encoding='utf-8'))['features']:
            if not f.get('geometry'):continue
            label=f['properties'].get('CLASSE','')
            if 'MEIO_FIO' not in label and 'MEIO FIO' not in label:continue
            g=transform(PROJECT.transform,shape(f['geometry']))
            if not g.intersects(region):continue
            # Lines explicitly tagged as lacking kerbs are not kerb geometry.
            if 'SEM_MEIO' in label or 'SEM MEIO' in label:continue
            self.curbs.append(g);self.curb_sources.append({'provider':'GeoContagem mapped curb','source_id':f['properties']['OBJECTID'],'surface':'unpaved' if 'NAO_PAVIMENTADA' in label else 'paved'})
        self.measurement_edges=list(self.curbs);self.measurement_sources=list(self.curb_sources)
        for f in json.loads((ROOT/'Data/raw/roads/cg_edges.geojson').read_text(encoding='utf-8'))['features']:
            if not f.get('geometry'):continue
            label=f['properties'].get('CLASSE','')
            if 'PAVIMENTADA' not in label or 'CONSTRU' in label or 'COM_MEIO_FIO' in label:continue
            g=transform(PROJECT.transform,shape(f['geometry']))
            if not g.intersects(region):continue
            self.measurement_edges.append(g);self.measurement_sources.append({'provider':'GeoContagem mapped road edge without kerb',
                'source_id':f['properties']['OBJECTID'],'surface':'unpaved' if 'NAO_PAVIMENTADA' in label else 'paved'})
        for r in rows('faixa-de-rodagem-rodovia'):
            g=from_wkt(r['GEOMETRIA'])
            if g.intersects(region):self.measurement_edges.append(g);self.measurement_sources.append({'provider':'PBH mapped highway edge','source_id':r['ID_FX_ROD'],'surface':None})
        self.curb_tree=STRtree(self.measurement_edges)
        for r in rows('canteiro-central'):
            g=from_wkt(r['GEOMETRIA'])
            if g.intersects(region):self.medians.append(g)
        for r in rows('circulacao-viaria2'):
            if not r['TIPO_TRECHO_CIRCULACAO'].startswith('Trecho de via'):continue
            g=from_wkt(r['GEOMETRIA'])
            if g.geom_type!='LineString' or g.length<1 or not g.intersects(region):continue
            self.flow.append(g);self.flow_records.append({'source_id':r['ID_TCV'],'name':normalize_name(r['LOGRADOURO']),
                'initial_node':r['ID_NO_CIRC_INICIAL'],'final_node':r['ID_NO_CIRC_FINAL']})
        self.flow_tree=STRtree(self.flow)
        for r in rows('fiscalizacao-eletronica'):
            g=from_wkt(r['GEOMETRIA'])
            if not g.intersects(region):continue
            try:speed=float(r['VELOCIDADE_REGULAMENTAR'].replace(',','.'))
            except (ValueError,AttributeError):continue
            if not 1<=speed<=150:continue
            lon,lat=UNPROJECT.transform(g.x,g.y)
            self.speed_points.append({'id':r['ID_FISCALIZACAO_ELETRONICA'],'provider':'PBH enforcement location',
                'lat':lat,'lon':lon,'maxspeed_kmh':speed,'location':r['DESC_LOC_CONTROLADOR_TRANSITO'],
                'direction_text':r['SENTIDO'],'scope':'point observation, not a whole-road speed limit'})

    def width(self,line):
        measurements=[];all_sources=[]
        for fraction in (.3,.7):
            p=line.interpolate(fraction,normalized=True);a=line.interpolate(max(0,fraction-.1),normalized=True);b=line.interpolate(min(1,fraction+.1),normalized=True)
            dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
            if n<1:return None
            nx,ny=-dy/n,dx/n;cross=LineString([(p.x-nx*16,p.y-ny*16),(p.x+nx*16,p.y+ny*16)])
            left=[];right=[]
            for i in self.curb_tree.query(cross,predicate='intersects'):
                hit=getattr(self,'measurement_edges',self.curbs)[i].intersection(cross)
                for point in getattr(hit,'geoms',[hit]):
                    if point.geom_type!='Point':continue
                    distance=(point.x-p.x)*nx+(point.y-p.y)*ny
                    if distance>.9:left.append((distance,int(i)))
                    if distance<-.9:right.append((-distance,int(i)))
            if not left or not right:return None
            l,li=min(left);r,ri=min(right);w=l+r
            if not 3<=w<=24 or max(l,r)>12:return None
            sources=getattr(self,'measurement_sources',self.curb_sources)
            measurements.append((w,(l-r)*.5));all_sources.extend([sources[li],sources[ri]])
        if abs(measurements[0][0]-measurements[1][0])>max(.8,min(v[0] for v in measurements)*.15):return None
        if abs(measurements[0][1]-measurements[1][1])>.7:return None
        categories={s['surface'] for s in all_sources}
        return {'width_m':round(sum(v[0] for v in measurements)*.5,3),'center_offset_m':round(sum(v[1] for v in measurements)*.5,3),
                'sources':all_sources,'surface':next(iter(categories)) if len(categories)==1 and None not in categories else None,
                'estimated':True}

    def direction(self,line,name,width=6):
        expected=normalize_name(name);observations=[];ids=set()
        for fraction in (.25,.75):
            p=line.interpolate(fraction,normalized=True);a=line.interpolate(max(0,fraction-.12),normalized=True);b=line.interpolate(min(1,fraction+.12),normalized=True)
            dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
            if n<.5:return None
            candidates=[]
            for i in self.flow_tree.query(p,predicate='dwithin',distance=7):
                record=self.flow_records[i]
                if expected and record['name'] and expected!=record['name']:continue
                g=self.flow[i]
                if not expected and g.distance(p)>2:continue
                along=g.project(p);u=g.interpolate(max(0,along-2));v=g.interpolate(min(g.length,along+2));vx,vy=v.x-u.x,v.y-u.y;vn=math.hypot(vx,vy)
                if vn<.1:continue
                dot=(dx*vx+dy*vy)/(n*vn)
                if abs(dot)<.96:continue
                candidates.append((g.distance(p),1 if dot>0 else -1,record['source_id']))
            if not candidates:return None
            signs=set()
            for distance,sign,source_id in candidates:
                if distance<=min(7,max(1.,width*.5-.3)):signs.add(sign);ids.add(source_id)
            # Missing reverse geometry is not proof of a legal one-way restriction.
            if signs!={1,-1}:return None
            observations.append('both')
        if len(set(observations))!=1:return None
        return {'direction':observations[0],'provider':'PBH opposing flows within carriageway (inferred corroboration)','source_ids':sorted(ids),'estimated':True}
