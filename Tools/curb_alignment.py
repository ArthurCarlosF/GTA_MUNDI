"""Recover an offset public road only from a stable pair of actual mapped kerbs."""
import math
from shapely.geometry import LineString,Polygon,mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

class CurbCorridorIndex:
    def __init__(self,curbs,sources):
        self.curbs=curbs;self.sources=sources;self.tree=STRtree(curbs)

    def propose(self,path,old_width):
        if path.length<8:return None
        stations=[];pair=None
        for fraction in (0,.125,.25,.375,.5,.625,.75,.875,1):
            distance=path.length*fraction;p=path.interpolate(distance)
            a=path.interpolate(max(0,distance-2));b=path.interpolate(min(path.length,distance+2))
            dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
            if n<.1:return None
            nx,ny=-dy/n,dx/n
            cross=LineString([(p.x-nx*18,p.y-ny*18),(p.x+nx*18,p.y+ny*18)])
            hits=[]
            for i in self.tree.query(cross,predicate='intersects'):
                g=self.curbs[i];intersection=g.intersection(cross)
                for h in getattr(intersection,'geoms',[intersection]):
                    if h.geom_type!='Point':continue
                    lines=list(g.geoms) if hasattr(g,'geoms') else [g]
                    edge=min(lines,key=lambda line:line.distance(h));along=edge.project(h)
                    u=edge.interpolate(max(0,along-1));v=edge.interpolate(min(edge.length,along+1))
                    vx,vy=v.x-u.x,v.y-u.y;vn=math.hypot(vx,vy)
                    if vn<.1 or abs((dx*vx+dy*vy)/(n*vn))<.9:continue
                    signed=(h.x-p.x)*nx+(h.y-p.y)*ny
                    hits.append((signed,int(i),(h.x,h.y)))
            # Duplicate surveys are not an extra street boundary.
            unique=[]
            for hit in sorted(hits):
                if not unique or abs(hit[0]-unique[-1][0])>.15:unique.append(hit)
            candidates=[]
            for low,high in zip(unique,unique[1:]):
                width=high[0]-low[0];offset=(high[0]+low[0])*.5
                if low[1]==high[1] or not 4.5<=width<=16 or not .6<=width/old_width<=2.5:continue
                # Only repair demonstrated lateral disagreement. Aligned streets stay untouched.
                if not (low[0]>.5 or high[0]<-.5) or not 1.5<=abs(offset)<=10:continue
                ids=tuple(sorted((low[1],high[1])))
                if pair is not None and ids!=pair:continue
                candidates.append((abs(offset),ids,low,high,width,offset))
            if not candidates:return None
            candidates.sort()
            if len(candidates)>1 and candidates[1][0]-candidates[0][0]<2:return None
            _,ids,low,high,width,offset=candidates[0];pair=ids
            stations.append({'fraction':fraction,'right':low[2],'left':high[2],'width_m':width,'offset_m':offset})
        widths=[s['width_m'] for s in stations];offsets=[s['offset_m'] for s in stations]
        if max(widths)-min(widths)>max(1.,min(widths)*.2) or max(offsets)-min(offsets)>1.2:return None
        left=[s['left'] for s in stations];right=[s['right'] for s in stations]
        polygon=Polygon(left+right[::-1]);center=[((l[0]+r[0])*.5,(l[1]+r[1])*.5) for l,r in zip(left,right)]
        if not polygon.is_valid or polygon.area<10 or not polygon.buffer(1e-7).covers(LineString(center)):return None
        categories={self.sources[i]['surface'] for i in pair}
        return {'method':'Stable mapped kerb pair, nine cross-sections; existing center outside corridor at every station',
            'estimated':True,'polygon':{'type':'Polygon','coordinates':[list(polygon.exterior.coords)]},
            'centerline':center,'width_m':sum(widths)/len(widths),'offset_from_previous_m':sum(offsets)/len(offsets),
            'sources':[self.sources[i] for i in pair],'stations':stations,
            'surface':next(iter(categories)) if len(categories)==1 and None not in categories else None}

class ClosedCurbBlocks:
    """Use closed municipal block kerbs to recover road space at irregular junctions."""
    def __init__(self,curbs,sources):
        self.blocks=[];self.edges=[];self.sources=[]
        for curb,source in zip(curbs,sources):
            if source['provider']!='GeoContagem mapped curb' or source['surface']!='paved':continue
            if curb.geom_type!='LineString' or not curb.is_ring:continue
            polygon=Polygon(curb)
            if not polygon.is_valid or not 2000<=polygon.area<=1000000:continue
            self.blocks.append(polygon);self.edges.append(curb);self.sources.append(source)
        self.tree=STRtree(self.blocks)

    def propose(self,path,width):
        if path.length<8:return None
        radius=min(18,width*.5+10);search=path.buffer(radius,cap_style='flat',quad_segs=4)
        ids=list(self.tree.query(search,predicate='intersects'))
        if len(ids)<2:return None
        blocks=unary_union([self.blocks[i] for i in ids]);old=path.buffer(width*.5,quad_segs=4)
        free=search.difference(blocks)
        candidates=[g for g in getattr(free,'geoms',[free]) if g.geom_type=='Polygon' and g.area>10]
        if not candidates:return None
        candidates.sort(key=lambda p:p.distance(path))
        if len(candidates)>1 and candidates[1].distance(path)-candidates[0].distance(path)<2:return None
        polygon=candidates[0]
        if polygon.area>path.length*max(width,8)*2.5+200:return None
        contacts=[i for i in ids if polygon.boundary.intersection(self.edges[i].buffer(.15)).length>=5]
        if len(contacts)<2:return None
        contact_length=sum(polygon.boundary.intersection(self.edges[i].buffer(.15)).length for i in contacts)
        if contact_length<path.length*.8:return None
        misplaced=old.intersection(blocks).area>=old.area*.25 and path.intersection(blocks).length>=path.length*.25
        incomplete=polygon.difference(old).area>max(35,old.area*.3)
        if not misplaced and not incomplete:return None
        return {'method':'Street space outside closed municipal kerb blocks; misplaced or incompletely filled pavement. Junction outline is clipped by actual mapped kerbs.',
            'estimated':True,'polygon':mapping(polygon),'centerline':list(path.coords),'centerline_is_route':False,
            'width_m':width,'offset_from_previous_m':0,'surface':'paved','sources':[self.sources[i] for i in contacts],
            'stations':[],'label_path_note':'Original OSM label path retained for HUD proximity; this is not a validated vehicle route. The polygon provides the mapped street bounds.'}

def eligible(road,part):
    a=road['attributes']
    return bool(road['highway'] in {'residential','living_street','unclassified','tertiary','secondary','primary'}
        and a['car_access'] and a['width_estimated'] and a['bridge'] in ('no','false','0') and a['tunnel'] in ('no','false','0')
        and a.get('direction_source')!='OSM junction' and not part.get('curb_measurement') and not part.get('edge_measurement') and not part.get('curb_alignment'))
