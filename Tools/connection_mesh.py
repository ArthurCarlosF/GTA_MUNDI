"""Triangulated physical corridors, decks and genuine hollow tunnel interiors."""
import math,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'Dependencies/python')]
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely import constrained_delaunay_triangles

def basis(line,distance):
    p=line.interpolate(float(distance));a=line.interpolate(max(0,float(distance)-.2));b=line.interpolate(min(line.length,float(distance)+.2))
    dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
    if n<1e-8:raise ValueError('Degenerate connection tangent')
    return np.array((p.x,p.y)),np.array((-dy/n,dx/n))

class Mesh:
    def __init__(self):self.vertices=[];self.indices=[]
    def triangle(self,points):
        a,b,c=np.asarray(points,dtype=float)
        if np.linalg.norm(np.cross(b-a,c-a))<1e-8:return
        first=len(self.vertices);self.vertices.extend([a.tolist(),b.tolist(),c.tolist()]);self.indices.extend([first,first+1,first+2])
    def quad(self,a,b,c,d):self.triangle((a,c,b));self.triangle((b,c,d))
    def horizontal(self,poly,height):
        for part in getattr(poly,'geoms',[poly]):
            if part.geom_type!='Polygon':continue
            for t in constrained_delaunay_triangles(part).geoms:
                points=np.asarray([[x,y,height(x,y)] for x,y in list(t.exterior.coords)[:3]])
                if np.cross(points[1]-points[0],points[2]-points[0])[2]>0:points=points[::-1]
                self.triangle(points)
    def box(self,polygon,bottom,top):
        self.horizontal(polygon,lambda x,y:top);self.horizontal(polygon,lambda x,y:bottom)
        for ring in [polygon.exterior,*polygon.interiors]:
            for a,b in zip(ring.coords,list(ring.coords)[1:]):self.quad((*a,bottom),(*b,bottom),(*a,top),(*b,top))
    def beam(self,a,b,size=.06):
        a,b=np.asarray(a,float),np.asarray(b,float);direction=b-a
        if np.linalg.norm(direction)<1e-7:return
        direction/=np.linalg.norm(direction);side=np.cross(direction,(0,0,1))
        if np.linalg.norm(side)<.01:side=np.array((1.,0,0))
        side=side/np.linalg.norm(side)*size/2;up=np.cross(direction,side)
        corners=[a-side-up,a+side-up,a-side+up,a+side+up,b-side-up,b+side-up,b-side+up,b+side+up]
        for i,j,k,l in ((0,1,2,3),(4,5,6,7),(0,1,4,5),(2,3,6,7),(0,2,4,6),(1,3,5,7)):self.quad(corners[i],corners[j],corners[k],corners[l])

def stair_schedule(line,start,end,width,tags):
    """Quantized risers with level landings at genuine mapped direction changes."""
    coords=np.asarray(line.coords);lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(coords,axis=0),axis=1))];landings=[]
    for i in range(1,len(coords)-1):
        u=coords[i]-coords[i-1];v=coords[i+1]-coords[i]
        cosine=np.dot(u,v)/(np.linalg.norm(u)*np.linalg.norm(v))
        if cosine<math.cos(math.radians(35)):landings.append((max(0,lengths[i]-width*.6),min(line.length,lengths[i]+width*.6)))
    cuts=sorted({0.,line.length,*[x for interval in landings for x in interval]});active=[]
    for a,b in zip(cuts,cuts[1:]):
        if not any(lo<(a+b)/2<hi for lo,hi in landings):active.append((a,b))
    total=sum(b-a for a,b in active);difference=end-start;count=max(1,math.ceil(abs(difference)/.17))
    explicit=tags.get('step_count')
    if explicit and str(explicit).isdigit() and 1<=int(explicit)<=1000:count=int(explicit)
    if total<.1:active=[(0.,line.length)];total=line.length;landings=[]
    def progress(d):return sum(max(0,min(d,b)-a) for a,b in active)/total
    def floor(d):
        fraction=progress(d);step=min(count-1,int(max(0,fraction)*count))
        return start+difference*(step+(1 if difference>0 else 0))/count
    breaks=set(lengths.tolist()+cuts);done=0
    for a,b in active:
        for j in range(1,count):
            target=j*total/count
            if done<target<done+b-a:breaks.add(a+target-done)
        done+=b-a
    return np.array(sorted(breaks)),floor,[float((a+b)/2) for a,b in landings]

def corridor(profile):
    """Return geometry with global projected XY and ellipsoid height in meters."""
    line=profile['line'];d=np.asarray(profile['distance']);h=np.asarray(profile['height']);base=np.asarray(profile['base'])
    r=profile['record'];tags=r['tags'];kind=profile['kind'];attrs=r['attributes']
    width=max(.8,min(30,float(profile.get('corridor_width_m',attrs['width_m']))));half=width/2
    top=Mesh();body=Mesh();rails=Mesh();holes=[];outline=[];route=[]
    reference=profile.get('appearance_reference') or {};family=reference.get('family','generic_estimated')
    rail_color={'green_enclosed':(64,111,81),'steel_light':(189,196,192),'steel_red':(148,55,40),
        'steel_yellow':(206,165,38)}.get(family,(155,155,150))
    # A tunnel's vertical opening is separate from its legal maxheight tag.
    clearance=profile.get('clearance_m',0)
    if kind=='stairs':
        distances,stair_floor,landings=stair_schedule(line,float(h[0]),float(h[-1]),width,tags)
        height=np.array([stair_floor(float(x)) for x in distances])
    else:distances=d;height=h;landings=[]
    for j,(a,b) in enumerate(zip(distances,distances[1:])):
        if b-a<1e-7:continue
        p,n=basis(line,a);q,m=basis(line,b)
        left=p+n*half;right=p-n*half;next_left=q+m*half;next_right=q-m*half
        poly=Polygon((left,right,next_right,next_left))
        if not poly.is_valid or poly.area<1e-8:continue
        za,zb=float(height[j]),float(height[j+1])
        if kind=='stairs':za=zb=stair_floor(float((a+b)/2))
        top.quad((*left,za+.025),(*right,za+.025),(*next_left,zb+.025),(*next_right,zb+.025))
        outline.append(poly);route.append([float((a+b)/2),float((za+zb)/2)])
        if kind in ('bridge','stairs'):
            thickness=.5 if kind=='bridge' else .18
            body.quad((*left,za-thickness),(*right,za-thickness),(*next_left,zb-thickness),(*next_right,zb-thickness))
            for u,v,z0,z1 in ((left,next_left,za,zb),(right,next_right,za,zb)):
                body.quad((*u,z0-thickness),(*v,z1-thickness),(*u,z0),(*v,z1))
            if kind=='stairs' and j:
                previous=stair_floor(float((distances[j-1]+a)/2))
                body.quad((*left,previous),(*right,previous),(*left,za),(*right,za))
        if kind=='tunnel':
            # Ground is removed inside the void; original surface is rebuilt
            # on top of a roof, keeping the crossed upper street supported.
            holes.append(poly.buffer(.02))
            topa=max(float(np.interp(a,d,base)),za+clearance+.4)
            topb=max(float(np.interp(b,d,base)),zb+clearance+.4)
            body.quad((*left,za+clearance),(*right,za+clearance),(*next_left,zb+clearance),(*next_right,zb+clearance))
            body.quad((*left,topa),(*right,topa),(*next_left,topb),(*next_right,topb))
            for u,v,z0,z1,ta,tb in ((left,next_left,za,zb,topa,topb),(right,next_right,za,zb,topa,topb)):
                body.quad((*u,z0),(*v,z1),(*u,ta),(*v,tb))
        elif kind=='approach':
            delta=(za-float(np.interp(a,d,base)),zb-float(np.interp(b,d,base)))
            if min(delta)<-.02:
                holes.append(poly.buffer(.02))
                for u,v in ((left,next_left),(right,next_right)):
                    body.quad((*u,za),(*v,zb),(*u,float(np.interp(a,d,base))),(*v,float(np.interp(b,d,base))))
            # Side retaining walls join raised approaches to the old terrain.
            elif max(delta)>.05:
                if not attrs.get('car_access',False) and max(delta)>.5:
                    # An elevated footbridge access is a suspended ramp, not an
                    # earth-filled wall. Filling it blocks neighbouring lower
                    # flights that correctly pass beneath/alongside the ramp.
                    body.quad((*left,za-.18),(*right,za-.18),(*next_left,zb-.18),(*next_right,zb-.18))
                    for u,v,z0,z1 in ((left,next_left,za,zb),(right,next_right,za,zb)):
                        body.quad((*u,z0-.18),(*v,z1-.18),(*u,z0),(*v,z1))
                else:
                    for u,v in ((left,next_left),(right,next_right)):
                        body.quad((*u,float(np.interp(a,d,base))),(*v,float(np.interp(b,d,base))),(*u,za),(*v,zb))
        elif kind=='stairs':holes.append(poly.buffer(.02))
        rail_needed=(kind=='bridge' or kind=='stairs' and tags.get('handrail') not in ('no','0','false'))
        if rail_needed and attrs.get('car_access',False):
            for sign in (-1,1):
                # A generic solid parapet is an estimated structural detail,
                # never presented as a measured real barrier or material.
                u=p+n*sign*(half-.08);v=q+m*sign*(half-.08)
                side=LineString((u,v)).buffer(.08,cap_style='flat')
                z0=(za+zb)/2;rails.box(side,z0,z0+.8)
    for distance in landings:
        p=line.interpolate(distance);pad=p.buffer(half,quad_segs=6);z=stair_floor(distance)
        top.horizontal(pad,lambda x,y:z+.025);body.horizontal(pad,lambda x,y:z-.18);outline.append(pad);holes.append(pad.buffer(.02))
    # Open pedestrian rails follow the full offset outline. Separate rails per
    # tread create diagonal barriers across hairpin landings, trapping capsules.
    pedestrian_ramp=kind=='approach' and not attrs.get('car_access',False) and max(h-base)>.5
    if kind=='bridge' and not attrs.get('car_access',False) or kind=='stairs' and tags.get('handrail') not in ('no','0','false') or pedestrian_ramp:
        for sign in (-1,1):
            side=line.offset_curve(sign*(half-.04),join_style='round')
            for edge in getattr(side,'geoms',[side]):
                if edge.geom_type!='LineString' or edge.is_empty or edge.length<1e-6:continue
                stations=np.linspace(0,edge.length,max(2,math.ceil(edge.length/1.5)+1));previous=None
                for s in stations:
                    p=edge.interpolate(float(s));at=line.project(p);z=stair_floor(at) if kind=='stairs' else float(np.interp(at,d,h))
                    point=np.array((p.x,p.y,z))
                    rails.beam(point,point+(0,0,1.05),.065)
                    if previous is not None:
                        for level in (.55,1.05):rails.beam(previous+(0,0,level),point+(0,0,level),.06)
                        if kind=='bridge' and family in ('green_enclosed','steel_light','steel_red','steel_yellow'):
                            # Dated photos establish the structural family, not
                            # these generated member sizes or panel spacing.
                            height=2.45 if family=='green_enclosed' else 2.2
                            rails.beam(previous+(0,0,height),point+(0,0,height),.09)
                            rails.beam(previous,point+(0,0,height),.07)
                            rails.beam(point,point+(0,0,height),.09)
                    previous=point
    if kind=='bridge' and family=='green_enclosed':
        for a,b in zip(d,d[1:]):
            p,n=basis(line,a);q,m=basis(line,b);za=float(np.interp(a,d,h))+2.5;zb=float(np.interp(b,d,h))+2.5
            # The roof echo was corrected to a candidate floor in the profile.
            # Keep a genuinely empty, walkable interior under this roof.
            rails.quad((*(p+n*(half+.12)),za),(*(p-n*(half+.12)),za),(*(q+m*(half+.12)),zb),(*(q-m*(half+.12)),zb))
    from shapely.ops import unary_union
    mask=unary_union(outline);hole=unary_union(holes)
    surface=attrs['surface'];material='Concrete' if kind=='stairs' else surface.title()
    if material not in ('Asphalt','Concrete','Cobble','Pavers','Gravel','Dirt','Paved','Unpaved','Metal','Wood','Unknown'):material='Paved'
    return {'floor':top,'body':body,'rails':rails,'footprint':mask,'hole':hole,'width_m':width,
        'material':'/Game/Roads/Materials/M_Road_'+material+'.M_Road_'+material,'route_samples':route,'rails_color':rail_color}
