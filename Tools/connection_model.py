"""Source-derived connection geometry. Vertical defaults are explicit estimates.

Original world/road files are never rewritten by this module. UTM is used only
offline; emitted tiles retain their existing WGS84/ENU double-precision frame.
"""
import json,math,sys,hashlib
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString,Point,Polygon,box
from shapely.ops import transform,substring
from shapely.strtree import STRtree
from prepare_world import Frame,key
from road_model import PROJECT,UNPROJECT,number

ECEF_TO_GEO=Transformer.from_crs(4978,4979,always_xy=True)
def face_height(faces,tree,point,tolerance=.03):
    selected=list(tree.query(point,predicate='intersects'))
    if not selected:
        selected=list(tree.query(point,predicate='dwithin',distance=tolerance))
        selected.sort(key=lambda i:tree.geometries[i].distance(point))
    if not selected:return None
    f=faces[selected[0]];normal=np.cross(f[1]-f[0],f[2]-f[0])
    return float(f[0,2]-(normal[0]*(point.x-f[0,0])+normal[1]*(point.y-f[0,1]))/normal[2])

class Terrain:
    def __init__(self,world):self.tiles={t['id']:t for t in world['tiles']};self.bbox=world['bbox']
    @lru_cache(maxsize=600)
    def tile(self,identity):
        data=json.loads((ROOT/'Data/generated'/self.tiles[identity]['file']).read_bytes());frame=Frame(*data['anchor'])
        mesh=data['sections'][0];v=np.asarray(mesh['vertices']);xyz=frame.origin+v@frame.basis
        # Never retain hundreds of thousands of municipal building vertices in
        # a terrain-only cache. Retain compact ground data for every region tile.
        data={'id':data['id'],'anchor':data['anchor'],'sections':[mesh]}
        lon,lat,height=ECEF_TO_GEO.transform(*xyz.T);x,y=PROJECT.transform(lon,lat)
        points=np.column_stack((x,y,height));faces=points[np.asarray(mesh['indices']).reshape(-1,3)]
        polygons=[Polygon(f[:,:2]) for f in faces]
        return data,frame,faces,polygons,STRtree(polygons)
    @lru_cache(maxsize=200000)
    def height(self,x,y):
        lon,lat=UNPROJECT.transform(x,y);west,south,east,north=self.bbox
        if not west-1e-7<=lon<=east+1e-7 or not south-1e-7<=lat<=north+1e-7:return None
        # The north/east boundary belongs to the final compiled tile, rather
        # than an absent next tile. Nudge only sub-millimetre boundary queries.
        lon=max(west+1e-9,min(east-1e-9,lon));lat=max(south+1e-9,min(north-1e-9,lat));x,y=PROJECT.transform(lon,lat)
        identity='_'.join(map(str,key(lat,lon)))
        if identity not in self.tiles:return None
        _,_,faces,_,tree=self.tile(identity)
        p=Point(x,y)
        return face_height(faces,tree,p)

def resample(line,spacing=3,extra=()):
    distances=np.linspace(0,line.length,max(2,math.ceil(line.length/spacing)+1))
    vertices=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.asarray(line.coords),axis=0),axis=1))]
    distances=np.unique(np.concatenate((distances,vertices)))
    if extra:distances=np.unique(np.concatenate((distances,np.asarray(extra))))
    return distances,np.array([(line.interpolate(float(d)).x,line.interpolate(float(d)).y) for d in distances])

def bounded_profile(distance,base,controls,slope):
    """A cone from each endpoint control joins its height to unmodified terrain.

    A raised abutment decays along the actual connected way, rather than ending
    abruptly. Lowered portals use the symmetric negative cone. Each control is
    exact, with contradictory controls explicitly rejected.
    """
    base=np.asarray(base,dtype=float);result=base.copy()
    for at,target in controls:
        original=float(np.interp(at,distance,base));delta=target-original
        # Decay the elevation *difference*, not an absolute plane: otherwise a
        # small bridge adjustment propagates downhill over kilometres of city.
        if delta>=0:result=np.maximum(result,base+np.maximum(0,delta-slope*np.abs(distance-at)))
        else:result=np.minimum(result,base-np.maximum(0,-delta-slope*np.abs(distance-at)))
    for at,target in controls:
        if abs(float(np.interp(at,distance,result))-target)>.05:raise ValueError('Incompatible endpoint elevation constraints')
    return result

def joined_profile(distance,base,controls,slope):
    """Keep every junction exact when preferred approach grades conflict.

    The grade envelope is a design preference, not evidence that a mapped
    connection does not exist. Interpolate correction between fixed shared
    controls; decay to zero outside them. Caller records this fallback.
    """
    targets={float(at):float(z)-float(np.interp(at,distance,base)) for at,z in controls}
    stations=sorted(targets);delta=np.interp(distance,stations,[targets[s] for s in stations])
    left=distance<stations[0];right=distance>stations[-1]
    for mask,end in ((left,stations[0]),(right,stations[-1])):
        value=targets[end];delta[mask]=np.sign(value)*np.maximum(0,abs(value)-slope*abs(distance[mask]-end))
    return np.asarray(base)+delta

def build_profiles(inventory,world):
    terrain=Terrain(world);region=transform(PROJECT.transform,box(*world['bbox']))
    from connection_evidence import Evidence
    evidence=Evidence();ground_observations={};deck_observations={}
    def measured_ground(x,y):
        g=evidence.ground(float(x),float(y))
        if g:ground_observations[f'{x:.3f},{y:.3f}']=g
        return g
    raw=json.loads((ROOT/'Data/raw/roads/extensions/osm_roads_current.json').read_bytes())['elements']
    ways={};incident=defaultdict(list);nodes={};fragments={}
    for w in raw:
        if w.get('tags',{}).get('highway') in ('construction','proposed','services','platform','corridor'):continue
        coords=[(p['lon'],p['lat']) for p in w.get('geometry',[]) if p and 'lon' in p]
        if len(coords)<2 or len(coords)!=len(w.get('nodes',[])):continue
        line=transform(PROJECT.transform,LineString(coords))
        if line.length<.25 or not line.intersects(region):continue
        original='way:'+str(w['id']);clipped=LineString(coords).intersection(box(*world['bbox']))
        parts=[transform(PROJECT.transform,p) for p in getattr(clipped,'geoms',[clipped]) if p.geom_type=='LineString']
        parts=[p for p in parts if p.length>.25]
        fragments[original]=[];old_coords=np.asarray(line.coords)
        for part_no,part in enumerate(parts):
            identity=original if len(parts)==1 else original+'/boundary:'+str(part_no);part_nodes=[]
            for xy in part.coords:
                distance=np.linalg.norm(old_coords-np.asarray(xy),axis=1);near=int(np.argmin(distance))
                n=w['nodes'][near] if distance[near]<.005 else -int(hashlib.sha256((original+str(tuple(round(v,4) for v in xy))).encode()).hexdigest()[:14],16)
                part_nodes.append(n);nodes[n]=xy;incident[n].append(identity)
            ways[identity]={'line':part,'nodes':part_nodes,'tags':w.get('tags',{}),'source_way_id':original};fragments[original].append(identity)
    records={}
    for r in inventory['connections']:
        for identity in fragments.get(r['id'],[]):records[identity]={**r,'id':identity,'source_way_id':r['id']}
    special={i for i,r in records.items() if r['kind']!='path'}
    all_lines=[w['line'] for w in ways.values()];all_ids=list(ways);tree=STRtree(all_lines)
    profiles={};pending=[];node_targets={};base_nodes={}
    stair_ground={};stair_endpoint_evidence={}
    for i in sorted(special):
        r=records[i];w=ways[i]
        if r['kind']!='stairs' or r['bridge']:continue
        endpoints=(w['nodes'][0],w['nodes'][-1]);observations=[measured_ground(*nodes[n]) for n in endpoints]
        stair_endpoint_evidence[i]=observations
        biases=[o['height_m']-terrain.height(*nodes[n]) for n,o in zip(endpoints,observations) if o and terrain.height(*nodes[n]) is not None]
        for n,o in zip(endpoints,observations):
            if o:stair_ground[n]=o['height_m']
            elif n not in stair_ground and biases:
                # A missing hit at one end is not a vertical datum jump. Keep
                # the local DEM relief with the reliable nearby endpoint bias.
                original=terrain.height(*nodes[n])
                if original is not None:stair_ground[n]=original+float(np.median(biases))
    def ground_node(n):
        if n not in base_nodes:base_nodes[n]=terrain.height(*nodes[n])
        return base_nodes[n]
    # First solve whole mapped bridge components with a shared design height.
    # This keeps adjacent bridge/steps fragments connected at the same OSM node.
    bridges={i for i in special if records[i]['bridge'] and not records[i]['tunnel']}
    remaining=set(bridges);components=[]
    while remaining:
        first=min(remaining);remaining.remove(first);todo=[first];component=[]
        while todo:
            i=todo.pop();component.append(i)
            for n in ways[i]['nodes']:
                for other in sorted(incident[n]):
                    if other in remaining:remaining.remove(other);todo.append(other)
        components.append(component)
    for component_no,component in enumerate(components):
        if component_no%10==0:print('Bridge component',component_no+1,'/',len(components),flush=True)
        heights=[];crossings=[];fit_points=[]
        for i in component:
            w=ways[i];d,xy=resample(w['line'],6)
            for x,y in xy:
                h=terrain.height(float(x),float(y))
                if h is not None:
                    heights.append(h)
                    if records[i]['kind']!='stairs':fit_points.append((x,y,h))
            for j in tree.query(w['line'],predicate='intersects'):
                other=all_ids[j]
                if other in component or set(w['nodes'])&set(ways[other]['nodes']):continue
                t=ways[other]['tags']
                try:lower_layer=float(t.get('layer',0));upper_layer=float(w['tags'].get('layer',1))
                except ValueError:continue
                if lower_layer>=upper_layer or t.get('tunnel') not in (None,'no','0','false'):continue
                intersection=w['line'].intersection(ways[other]['line'])
                for p in getattr(intersection,'geoms',[intersection]):
                    if p.geom_type!='Point':continue
                    observed=measured_ground(p.x,p.y)
                    h=observed['height_m'] if observed else terrain.height(p.x,p.y)
                    if h is None:continue
                    is_car=t.get('highway') not in ('footway','path','steps','pedestrian','cycleway')
                    clearance=(number(t.get('maxheight'),1,12) or (5 if is_car else 2.5))+.5
                    crossings.append({'upper':i,'lower':other,'point':[p.x,p.y],'under_ground_h':h,'clearance_estimated_m':clearance,'ground_evidence':observed})
        if not heights:pending.extend({'id':i,'reason':'Outside compiled terrain coverage'} for i in component);continue
        observed_deck=[]
        for i in component:
            if records[i]['kind']=='stairs':continue
            observation=evidence.deck(i,ways[i]['line'],records[i]['attributes']['width_m'])
            if observation:
                deck_observations[i]=observation
                observed_deck.extend((*s['xy'],s['height_m']) for s in observation['samples'])
        if observed_deck:fit_points=observed_deck
        points=np.asarray(fit_points or [(0,0,float(np.median(heights)))])
        origin=points[:,:2].mean(axis=0);design=np.column_stack((points[:,:2]-origin,np.ones(len(points))))
        fit=np.linalg.lstsq(design,points[:,2],rcond=None)[0];grade=np.linalg.norm(fit[:2])
        if grade>.06:fit[:2]*=.06/grade
        def plane(x,y):return float(np.dot(np.array((x,y))-origin,fit[:2])+fit[2])
        lift=max([.15]+[c['under_ground_h']+c['clearance_estimated_m']+.5-plane(*c['point']) for c in crossings])
        for i in component:
            r=records[i];w=ways[i];d,xy=resample(w['line']);base=[terrain.height(float(x),float(y)) for x,y in xy]
            if any(h is None for h in base):pending.append({'id':i,'reason':'Structure crosses data boundary; needs clipped continuation'});continue
            # Ramps/stairs on elevated pedestrian structures join their low end to
            # ground when that node has an ordinary mapped continuation.
            start=plane(*xy[0])+lift;end=plane(*xy[-1])+lift
            access_sides=[]
            for side,n in enumerate((w['nodes'][0],w['nodes'][-1])):
                has_ground=any(j not in bridges and records.get(j,{}).get('kind')!='tunnel' for j in incident[n])
                if has_ground and r['kind']=='stairs':
                    access_sides.append(side)
                    observation=measured_ground(*nodes[n]);ground=observation['height_m'] if observation else stair_ground.get(n,base[0 if side==0 else -1])
                    if side==0:start=ground
                    else:end=ground
            endpoint_design=None
            if r['kind']=='stairs' and abs(end-start)>w['line'].length*.6 and len(access_sides)==1:
                endpoint_design={'original_estimated_endpoints_m':[float(start),float(end)],
                    'reason':'Short mapped stair flight cannot span estimated deck-to-ground rise; move the access junction and continue the rise along its existing connected approach, preserving mapped XY',
                    'estimated_max_stair_grade':.6}
                sign=math.copysign(1,end-start)
                if access_sides[0]==0:start=end-sign*w['line'].length*.6
                else:end=start+sign*w['line'].length*.6
            h=start+(end-start)*d/d[-1]
            if r['kind']!='stairs':h=np.asarray([plane(x,y)+lift for x,y in xy])
            profiles[i]={'id':i,'kind':'stairs' if r['kind']=='stairs' else 'bridge','line':w['line'],
                'distance':d,'xy':xy,'height':h,'base':np.asarray(base),'record':r,'crossings':crossings,
                'vertical_source':('PBH 2015 laser candidate deck, constrained to estimated mapped crossing clearance' if observed_deck else 'Estimated shared bridge-component deck; compiled terrain and mapped lower crossings, not surveyed deck altitude'),
                'appearance_reference':evidence.style(i),'deck_evidence':deck_observations.get(i),'access_elevation_design':endpoint_design}
            for n,z in ((w['nodes'][0],h[0]),(w['nodes'][-1],h[-1])):node_targets[n]=float(z)
        # The old DEM may include the bridge roof. Regrade a genuinely mapped
        # lower road to MDT ground at the crossing, retaining its approved XY
        # pavement outline. Never apply this to another special structure.
        for c in crossings:
            other=c['lower'];point=Point(c['point'])
            if other in special or not c['ground_evidence']:continue
            w=ways[other];n=-int(hashlib.sha256((other+str(c['point'])).encode()).hexdigest()[:14],16)
            nodes[n]=tuple(c['point']);incident[n]=[other]
            if n not in w['nodes']:w['nodes'].append(n);w['nodes'].sort(key=lambda a:w['line'].project(Point(nodes[a])))
            node_targets[n]=c['under_ground_h']
    # Buried corridors have a real void. Their entrances are joined by the
    # actual incident ways; the ground mesh is cut only inside those corridors.
    for i in sorted(special-bridges):
        r=records[i];w=ways[i];d,xy=resample(w['line']);base=[terrain.height(float(x),float(y)) for x,y in xy]
        if any(h is None for h in base):pending.append({'id':i,'reason':'Connection crosses compiled boundary'});continue
        if r['kind']=='tunnel':
            car=r['attributes']['car_access'];clearance=(number(r['tags'].get('maxheight'),1,12) or (5 if car else 2.5))+.3
            h=np.asarray(base)-clearance-.6
            # Eliminate DEM humps by enforcing an estimated grade envelope.
            for _ in range(2):
                for j in range(1,len(h)):h[j]=min(h[j],h[j-1]+.12*(d[j]-d[j-1]))
                for j in range(len(h)-2,-1,-1):h[j]=min(h[j],h[j+1]+.12*(d[j+1]-d[j]))
            # Covered passages can share a mapped entrance with an elevated
            # structure. Respect the shared endpoint rather than contradicting
            # it by blindly burying that entrance beneath the DEM again.
            controls=[(float(d[k]),node_targets[n]) for k,n in ((0,w['nodes'][0]),(-1,w['nodes'][-1])) if n in node_targets]
            if controls:
                targets={0.:float(h[0]),float(d[-1]):float(h[-1])};targets.update(controls)
                h=np.interp(d,sorted(targets),[targets[a] for a in sorted(targets)])
            extra={'clearance_m':clearance}
        else:
            observations=stair_endpoint_evidence.get(i,[None,None])
            # All ordinary stair endpoints share the best ground solution,
            # independent of OSM ID processing order. Bridge targets prevail.
            bridge_nodes={n for j in bridges for n in (ways[j]['nodes'][0],ways[j]['nodes'][-1])}
            for n in (w['nodes'][0],w['nodes'][-1]):
                if n in stair_ground and n not in bridge_nodes:node_targets[n]=stair_ground[n]
            start=node_targets.get(w['nodes'][0],stair_ground.get(w['nodes'][0],base[0]));end=node_targets.get(w['nodes'][-1],stair_ground.get(w['nodes'][-1],base[-1]))
            h=start+(end-start)*d/d[-1];extra={'ground_endpoint_evidence':observations}
        profiles[i]={'id':i,'kind':r['kind'],'line':w['line'],'distance':d,'xy':xy,'height':h,
            'base':np.asarray(base),'record':r,'vertical_source':'Estimated from available MDT endpoints, compiled terrain, shared nodes and OSM clearance where present','appearance_reference':evidence.style(i),**extra}
        for n,z in ((w['nodes'][0],h[0]),(w['nodes'][-1],h[-1])):
            if n in node_targets and abs(node_targets[n]-z)>.2:
                pending.append({'id':i,'node':n,'reason':'Contradictory bridge/tunnel elevation at shared OSM node'})
            node_targets[n]=float(z)
    # Propagate abutment/portal grades over connected ordinary ways. Persistent
    # node controls prevent cracks where an approach crosses another tile/way.
    changed=True;iterations=0
    print('Structures profiled; propagating shared access elevations',len(profiles),flush=True)
    while changed and iterations<30:
        changed=False;iterations+=1
        for n,z in list(node_targets.items()):
            for i in incident[n]:
                if i in special:continue
                w=ways[i];line=w['line'];near=[]
                for position,other in enumerate(w['nodes']):
                    h=ground_node(other)
                    if h is None:continue
                    at=line.project(Point(nodes[other]));distance=abs(at-line.project(Point(nodes[n])))
                    slope=.083 if w['tags'].get('highway') in ('footway','path','pedestrian','cycleway') else .10
                    delta=z-ground_node(n)
                    target=h+math.copysign(max(0,abs(delta)-slope*distance),delta)
                    if abs(target-h)<.05:continue
                    old=node_targets.get(other,h)
                    if abs(target-h)>abs(old-h)+.02:node_targets[other]=float(target);changed=True
    for i,w in ways.items():
        if i in profiles or i in special:continue
        controls=[]
        for n in w['nodes']:
            if n in node_targets:controls.append((w['line'].project(Point(nodes[n])),node_targets[n]))
        if not controls:continue
        d,xy=resample(w['line'],extra=[c[0] for c in controls]);base=[terrain.height(float(x),float(y)) for x,y in xy]
        if any(h is None for h in base):pending.append({'id':i,'reason':'Approach crosses boundary'});continue
        slope=.083 if w['tags'].get('highway') in ('footway','path','pedestrian','cycleway') else .10
        fallback=False
        try:h=bounded_profile(d,base,controls,slope)
        except ValueError:h=joined_profile(d,base,controls,slope);fallback=True
        if max(abs(h-np.asarray(base)))<.05:continue
        if i in records:r=records[i]
        else:
            from road_model import attributes
            r={'id':i,'tags':w['tags'],'attributes':attributes(w['tags']),'municipal_matches':[]}
        profiles[i]={'id':i,'kind':'approach','line':w['line'],'distance':d,'xy':xy,'height':h,'base':np.asarray(base),
            'record':r,'vertical_source':'Estimated transition on the mapped connected way; endpoint elevation constraints',
            'preferred_grade_envelope_exceeded':fallback}
    from fetch_connection_sources import RAW,save
    from connection_heights import fit_network
    design=fit_network(profiles,ways,nodes,incident,terrain);save(RAW/'joint_height_design.json',design)
    if not design['success']:raise ValueError('Joint connection height design is infeasible; do not generate/install disconnected floors: '+design['status'])
    save(RAW/'elevation_evidence.json',{'ground_queries':ground_observations,'accepted_deck_profiles':deck_observations,
        'scope':'2015 dated laser observations; estimated datum conversion, deck interpretation and design clearances. No present-day measured replica claim.'})
    return profiles,pending,terrain
