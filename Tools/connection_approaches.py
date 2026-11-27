"""Regrade car approaches inside their approved pavement outlines.

The road's corrected shape, categories and paint are retained. Height changes
are separate from the original immutable world/road data. Do not resurrect an
offset OSM buffer when municipal kerbs already fixed the carriageway.
"""
import math
from collections import defaultdict
import numpy as np,shapely
from shapely.geometry import LineString,Point,Polygon
from shapely.ops import substring,transform,unary_union
from shapely.strtree import STRtree
from road_model import PROJECT
from connection_mesh import Mesh
from connection_model import ECEF_TO_GEO

def outline(profile,road):
    line=transform(PROJECT.transform,LineString(road['geometry']));path=profile['line']
    lo,hi=sorted((line.project(Point(path.coords[0])),line.project(Point(path.coords[-1]))))
    if hi-lo<.1:lo=0;hi=line.length
    parts=[]
    for p in road['parts']:
        if p['to_m']<lo-.05 or p['from_m']>hi+.05:continue
        piece=substring(line,max(lo,p['from_m']),min(hi,p['to_m']))
        if piece.geom_type!='LineString' or piece.length<.05:continue
        a=p.get('curb_alignment');offset=p.get('center_offset_m',0)
        if a:
            polygon=shapely.geometry.shape(a['polygon']).intersection(piece.buffer(p['width_m']/2+abs(offset)+12,cap_style='flat'))
        else:
            moved=piece.offset_curve(offset) if offset else piece
            if moved.geom_type!='LineString' or moved.is_empty:moved=piece
            polygon=moved.buffer(p['width_m']/2,cap_style='flat',join_style='round')
        parts.append(polygon)
        attrs=road['attributes'];sidewalk=attrs.get('sidewalk')
        if sidewalk in ('both','left','right'):
            w=attrs.get('sidewalk_width_m') or 1.5
            for sign in ((-1,1) if sidewalk=='both' else (1,) if sidewalk=='left' else (-1,)):
                edge=piece.offset_curve(offset+sign*(p['width_m']/2+w/2))
                if edge.geom_type=='LineString' and not edge.is_empty:parts.append(edge.buffer(w/2,cap_style='flat'))
    return unary_union(parts)

def groups(profiles,rules):
    by_id={r['id']:r for r in rules};selected=[]
    for p in profiles:
        if p['kind']!='approach' or not p['record']['attributes']['car_access']:continue
        road=by_id.get(p.get('source_way_id',p['id']))
        if not road:continue
        polygon=outline(p,road)
        if polygon.is_empty:continue
        p['approved_approach_outline']=polygon;selected.append(p)
    tree=STRtree([p['approved_approach_outline'] for p in selected]);parent=list(range(len(selected)))
    def root(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,p in enumerate(selected):
        for j in tree.query(p['approved_approach_outline'],predicate='intersects'):
            j=int(j)
            if j<=i:continue
            shared=p['approved_approach_outline'].intersection(selected[j]['approved_approach_outline'])
            if shared.is_empty:continue
            point=shared.representative_point()
            def delta(q):return float(np.interp(q['line'].project(point),q['distance'],np.asarray(q['height'])-q['base']))
            if abs(delta(p)-delta(selected[j]))<.3:parent[root(j)]=root(i)
    sets=defaultdict(list)
    for i,p in enumerate(selected):sets[root(i)].append(p)
    return [{'profiles':ps,'polygon':unary_union([p['approved_approach_outline'] for p in ps])} for ps in sets.values()]

def displacement(group,xy):
    points=shapely.points(np.asarray(xy));total=np.zeros(len(points));weights=np.zeros(len(points))
    for p in group['profiles']:
        inside=shapely.covers(p['approved_approach_outline'].buffer(.025),points)
        if not inside.any():continue
        at=shapely.line_locate_point(p['line'],points[inside]);distance=shapely.distance(points[inside],p['line']);w=1/(distance+.2)**2
        total[inside]+=np.interp(at,p['distance'],np.asarray(p['height'])-p['base'])*w;weights[inside]+=w
    return np.divide(total,weights,out=np.zeros(len(points)),where=weights>0)

def shifted(section,frame,group):
    if not section:return None
    v=np.asarray(section['vertices']);absolute=frame.origin+v@frame.basis;lon,lat,h=ECEF_TO_GEO.transform(*absolute.T);x,y=PROJECT.transform(lon,lat)
    delta=displacement(group,np.column_stack((x,y)))
    local=frame.local(lat,lon,h+delta)
    return {**section,'vertices':np.round(local,5).tolist()}

def densify(section,edge_limit=3):
    vertices=np.asarray(section['vertices']);out=[]
    def triangle(f):
        lengths=[np.linalg.norm(f[(i+1)%3]-f[i]) for i in range(3)];i=int(np.argmax(lengths))
        if lengths[i]<=edge_limit:out.extend(f);return
        j=(i+1)%3;k=(i+2)%3;mid=(f[i]+f[j])/2
        triangle(np.asarray((f[i],mid,f[k])));triangle(np.asarray((mid,f[j],f[k])))
    for f in vertices[np.asarray(section['indices']).reshape(-1,3)]:triangle(f)
    return {**section,'vertices':np.round(out,5).tolist(),'indices':list(range(len(out)))}

def boundary_body(group,terrain):
    mesh=Mesh()
    for polygon in getattr(group['polygon'],'geoms',[group['polygon']]):
        if polygon.geom_type!='Polygon':continue
        for ring in [polygon.exterior,*polygon.interiors]:
            line=LineString(ring.coords);stations=np.linspace(0,line.length,max(2,math.ceil(line.length/3)+1))
            xy=np.asarray([(line.interpolate(float(d)).x,line.interpolate(float(d)).y) for d in stations]);delta=displacement(group,xy)
            ground=[terrain.height(float(x),float(y)) for x,y in xy]
            for i in range(len(xy)-1):
                if ground[i] is None or ground[i+1] is None:continue
                a,b=xy[i],xy[i+1];h0,h1=ground[i],ground[i+1]
                mesh.quad((*a,h0),(*b,h1),(*a,h0+delta[i]),(*b,h1+delta[i+1]))
    return mesh
