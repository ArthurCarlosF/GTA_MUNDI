"""Normalize real road attributes and conservatively match municipal surveys.

Missing, inferred and contradictory information is retained, never silently promoted
to a field measurement. Municipal right-of-way width is not carriageway width.
"""
import csv
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
from pyproj import Transformer
from shapely import from_wkt
from shapely.geometry import Point,LineString,shape
from shapely.ops import transform
from shapely.strtree import STRtree

PROJECT=Transformer.from_crs(4326,31983,always_xy=True)
UNPROJECT=Transformer.from_crs(31983,4326,always_xy=True)
CAR_TYPES={'motorway','trunk','primary','secondary','tertiary','unclassified','residential','living_street','service','busway',
           'motorway_link','trunk_link','primary_link','secondary_link','tertiary_link','track'}
SURFACES={'asphalt':'asphalt','concrete':'concrete','cement':'concrete','concrete:plates':'concrete',
          'concrete:lanes':'concrete','paving_stones':'pavers','sett':'cobble','cobblestone':'cobble',
          'unhewn_cobblestone':'cobble','gravel':'gravel','fine_gravel':'gravel','compacted':'gravel',
          'dirt':'dirt','ground':'dirt','earth':'dirt','sand':'dirt','unpaved':'unpaved',
          'paved':'paved','metal':'metal','wood':'wood'}

def number(value,low,high):
    if value is None:return None
    text=str(value).strip().lower().replace(',','.')
    m=re.fullmatch(r'(\d+(?:\.\d+)?)\s*(m|km/h|kmh|mph)?',text)
    if not m:return None
    n=float(m[1])*(1.609344 if m[2]=='mph' else 1)
    return n if low<=n<=high else None

def normalize_name(value):
    text=unicodedata.normalize('NFKD',value or '').encode('ascii','ignore').decode().upper()
    text=re.sub(r'[^A-Z0-9 ]',' ',text)
    text=re.sub(r'\b(PROFESSORA|PROFESSOR)\b','PROF',text)
    text=re.sub(r'^(RUA|R|AVENIDA|AV|ESTRADA|RODOVIA|TRAVESSA|PRACA|ALAMEDA)\s+','',text)
    return ' '.join(text.split())

def attributes(tags):
    explicit=tags.get('oneway')
    if explicit in ('yes','1','true'):direction='forward'
    elif explicit=='-1':direction='reverse'
    elif explicit in ('no','0','false'):direction='both'
    elif tags.get('junction')=='roundabout' or tags.get('highway')=='motorway':direction='forward'
    elif explicit:direction='unknown'
    else:direction='both'
    lanes=number(tags.get('lanes'),1,12)
    if lanes is not None and not lanes.is_integer():lanes=None
    width=number(tags.get('width'),.5,40)
    if width is None:
        width=min(30,lanes*3.2) if lanes else {'motorway':10,'trunk':9,'primary':8,'secondary':7,'tertiary':7,
            'residential':6,'service':4,'footway':1.8,'path':1.5,'steps':1.8,'cycleway':2.5,'track':3.5}.get(tags.get('highway'),5)
        width_source='estimated from lanes' if lanes else 'estimated from road class'
    else:width_source='OSM width'
    access=tags.get('motor_vehicle',tags.get('vehicle',tags.get('access','yes')))
    return {'surface':SURFACES.get(tags.get('surface'),'unknown'),'surface_source':'OSM surface' if tags.get('surface') in SURFACES else 'missing',
            'width_m':width,'width_source':width_source,'width_estimated':width_source!='OSM width',
            'lanes':int(lanes) if lanes else None,'lanes_forward':number(tags.get('lanes:forward'),0,12),
            'lanes_backward':number(tags.get('lanes:backward'),0,12),'direction':direction,
            'direction_source':'OSM oneway' if explicit else 'OSM junction' if tags.get('junction')=='roundabout' else 'OSM motorway implied oneway' if tags.get('highway')=='motorway' else 'OSM default, not field verified',
            'maxspeed_kmh':number(tags.get('maxspeed'),1,150),'maxspeed_raw':tags.get('maxspeed'),
            'lane_markings':tags.get('lane_markings','unknown'),'divider':tags.get('divider'),
            'car_access':tags.get('highway') in CAR_TYPES and access not in ('no','private','agricultural','forestry'),
            'access_raw':access,'access_conditional':tags.get('access:conditional'),
            'bridge':tags.get('bridge','no'),'tunnel':tags.get('tunnel','no'),'layer':tags.get('layer','0'),
            'sidewalk':tags.get('sidewalk','unknown'),'sidewalk_width_m':number(tags.get('sidewalk:width'),.5,8)}

class SurveyIndex:
    def __init__(self):
        raw=ROOT/'Data/raw/roads';self.records=[];self.geometries=[];self.edge_geometries=[]
        for feature in json.loads((raw/'cg_pavement.geojson').read_text(encoding='utf-8'))['features']:
            if not feature.get('geometry'):continue
            props=feature['properties'];label=(props.get('CLASSE') or '').upper()
            if 'PAVIMENTADA' not in label or 'CONSTRU' in label:continue
            self.add(transform(PROJECT.transform,shape(feature['geometry'])),{'provider':'GeoContagem pavement',
                'source_id':props.get('OBJECTID_12_13'),'name':props.get('Nome_lograd'),'surface':'paved',
                'raw_class':label,'has_curb':'COM MEIO FIO' in label,'survey_date':None})
        current=raw/'extensions/trecho-com-pavimentacao-3.csv'
        with (current if current.exists() else raw/'pbh_pavement.csv').open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f,delimiter=';'):
                if row.get('LADO_PAV') not in ('Ambos','AMBOS'):continue
                pavement=row.get('TP_PAV','').strip().lower()
                surface={'asfalto':'asphalt','cimento':'concrete','poliédrico':'cobble','poliedrico':'cobble',
                    'bloquete':'pavers','intertravado':'pavers','terra':'dirt','cascalho':'gravel','calçamento':'cobble'}.get(pavement)
                if not surface:
                    if row.get('IND_PAV','').strip().upper() in ('N','NAO','NÃO'):surface='unpaved'
                    elif row.get('IND_PAV','').upper() in ('S','SIM'):surface='paved'
                    else:continue
                try:g=from_wkt(row['GEOMETRIA'])
                except Exception:continue
                self.add(g,{'provider':'PBH pavement','source_id':row.get('ID_PAV'),'name':None,'surface':surface,
                    'raw_class':row.get('TP_PAV'),'survey_date':row.get('DATA'),'has_curb':None})
        self.tree=STRtree(self.geometries)
        for feature in json.loads((raw/'cg_edges.geojson').read_text(encoding='utf-8'))['features']:
            if feature.get('geometry') and feature['properties'].get('CLASSE')=='VIA_PAVIMENTADA_COM_MEIO_FIO':
                self.edge_geometries.append(transform(PROJECT.transform,shape(feature['geometry'])))
        self.edge_tree=STRtree(self.edge_geometries)

    def add(self,geometry,record):
        if geometry.is_empty:return
        # All municipal references retained here already use SIRGAS2000 UTM 23S.
        if not geometry.intersects(self.region()):return
        self.geometries.append(geometry);self.records.append(record)

    @staticmethod
    def region():
        from shapely.geometry import box
        x0,y0=PROJECT.transform(-44.095,-20.045);x1,y1=PROJECT.transform(-43.99,-19.93)
        return box(x0-50,y0-50,x1+50,y1+50)

    def match(self,line,name):
        p=line.interpolate(.5,normalized=True);a=line.interpolate(.25,normalized=True);b=line.interpolate(.75,normalized=True)
        dx,dy=b.x-a.x,b.y-a.y;norm=math.hypot(dx,dy)
        if norm<.01:return None
        expected_name=normalize_name(name);choices=[]
        for index in self.tree.query(p,predicate='dwithin',distance=8):
            g=self.geometries[index];record=self.records[index];actual_name=normalize_name(record.get('name'))
            if expected_name and actual_name and expected_name!=actual_name:continue
            distance=g.distance(p)
            if not (expected_name and actual_name) and distance>3:continue
            # The nearest tangent prevents joining a crossing street by proximity alone.
            lines=list(g.geoms) if hasattr(g,'geoms') else [g]
            nearest=min(lines,key=lambda x:x.distance(p));along=nearest.project(p)
            c=nearest.interpolate(max(0,along-2));d=nearest.interpolate(min(nearest.length,along+2))
            nx,ny=d.x-c.x,d.y-c.y;nn=math.hypot(nx,ny)
            if nn<.1:continue
            alignment=abs((dx*nx+dy*ny)/(norm*nn))
            if alignment<.92:continue
            score=distance+20*(1-alignment)+(1 if record['surface']=='paved' else 0)
            choices.append((score,{**record,'distance_m':round(distance,3),'alignment':round(alignment,5)}))
        return min(choices,key=lambda x:x[0])[1] if choices else None

    def surveyed_width(self,line):
        """Measure between opposing mapped curb lines, away from intersections.

        This is derived survey geometry, not an OSM width or an engineering measurement.
        Require two consistent cross-sections; reject ambiguous/one-sided results.
        """
        widths=[];offsets=[]
        for fraction in (.3,.7):
            p=line.interpolate(fraction,normalized=True);a=line.interpolate(max(0,fraction-.05),normalized=True);b=line.interpolate(min(1,fraction+.05),normalized=True)
            dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
            if n<.1:return None
            nx,ny=-dy/n,dx/n;cross=LineString([(p.x-nx*18,p.y-ny*18),(p.x+nx*18,p.y+ny*18)])
            distances=[]
            for i in self.edge_tree.query(cross,predicate='intersects'):
                hit=self.edge_geometries[i].intersection(cross)
                for part in getattr(hit,'geoms',[hit]):
                    if part.geom_type=='Point':distances.append((part.x-p.x)*nx+(part.y-p.y)*ny)
            left=sorted(x for x in distances if x>.75);right=sorted(-x for x in distances if x<-.75)
            if not left or not right:return None
            if not 2.5<=left[0]+right[0]<=24:return None
            # A centerline too close to one edge is not enough evidence for road width.
            if max(left[0],right[0])>12:return None
            widths.append(left[0]+right[0])
            offsets.append((left[0]-right[0])*.5)
        if abs(widths[0]-widths[1])>=max(1.,min(widths)*.15) or abs(offsets[0]-offsets[1])>.75:return None
        return sum(widths)/len(widths),sum(offsets)/len(offsets)
