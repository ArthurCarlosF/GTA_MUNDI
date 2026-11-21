"""Local, dated observations from reviewed public photographs; no whole-way extrapolation."""
import json,math
from collections import defaultdict,Counter
from shapely.geometry import Point,LineString,shape,box
from shapely.ops import transform,substring
from road_extensions import ExtensionIndex
from road_model import ROOT,PROJECT,attributes

class PhotoIndex:
    def __init__(self):
        path=ROOT/'Data/references/road_photo_observations.json';self.by_way=defaultdict(list)
        if path.exists():
            for p in json.loads(path.read_text(encoding='utf-8'))['observations']:
                self.by_way['way:'+str(p['way_id'])].append((Point(*PROJECT.transform(p['lon'],p['lat'])),p))
    def match(self,way_id,line):
        center=line.interpolate(.5,normalized=True);choices=[]
        for point,p in self.by_way.get(way_id,[]):
            distance=center.distance(point)
            if distance<=35 and line.distance(point)<=25:choices.append((distance,p))
        return min(choices,key=lambda c:c[0])[1] if choices else None

def update_surface(road,part,photo):
    if not photo:return False
    part['photo_observation']={k:photo[k] for k in ('photo_id','way_id','date','lat','lon','surface','scope')}
    if photo['surface'] not in ('asphalt','cobble','paved') or road['attributes']['surface'] not in ('unknown','paved'):return False
    if photo['surface']=='paved' and part['surface']!='unknown':return False
    survey=part.get('survey');date=(survey or {}).get('survey_date')
    newer_survey=bool(date and str(date)[:10]>=photo['date'][:10])
    if part['surface'] not in ('unknown','paved') and (not date or newer_survey):return False
    if part['surface']==photo['surface']:return False
    part['prior_surface']=part['surface'];part['prior_surface_source']=part['surface_source']
    part['surface']=photo['surface'];part['surface_source']='KartaView dated photograph interpretation';return True

def speed_observations(existing,photos):
    # Photo GPS locates the camera, not the sign. Never promote this into a way maxspeed.
    points=[p for p in existing if p.get('provider')!='KartaView historical speed sign']
    for p in photos:
        speed=p.get('speed_sign_kmh')
        if not isinstance(speed,(int,float)) or not 1<=speed<=150:continue
        points.append({'id':p['photo_id'],'provider':'KartaView historical speed sign','lat':p['lat'],'lon':p['lon'],
            'maxspeed_kmh':speed,'date':p['date'],'position_estimated':True,'way_id':p['way_id'],
            'scope':'Historical photographed sign near camera GPS; not surveyed sign coordinates or current whole-road legal limit'})
    return points

def paint_lines(path,width,lanes,direction,photo,bridge=False):
    """Representative placement only, restricted to a photographed local segment."""
    if not photo or bridge:return []
    lines=[]
    if photo.get('white_dashed_visible') and not photo.get('mixed_white_lane_styles') and direction in ('forward','reverse') and lanes and 2<=lanes<=6:
        lane_width=min(3.5,width/lanes)
        for i in range(1,lanes):lines.append(((i-lanes*.5)*lane_width,'paint_white',False))
    if direction=='both' and photo.get('yellow_center_dashed_visible'):lines.append((0.,'paint_yellow',False))
    if direction=='both' and photo.get('yellow_center_single_visible'):lines.append((0.,'paint_yellow',True))
    if direction=='both' and photo.get('yellow_center_double_visible'):
        lines.extend([(-.12,'paint_yellow',True),(.12,'paint_yellow',True)])
    result=[]
    for offset,kind,solid in lines:
        curve=path.offset_curve(offset,join_style='round') if offset else path
        if curve.is_empty or curve.geom_type!='LineString':continue
        if solid:result.append((curve.buffer(.06,cap_style='flat',quad_segs=2),kind));continue
        # Dimensions are simulated; the photo confirms appearance, not measured dash geometry.
        for start in range(0,math.ceil(curve.length),9):
            end=min(curve.length,start+3.)
            if end>start+.05:result.append((substring(curve,start,end).buffer(.06,cap_style='flat',quad_segs=2),kind))
    return result

def from_rules(stage):
    rules=json.loads((stage/'road_rules.json').read_bytes());previous=json.loads((stage/'roads.json').read_bytes())
    return from_records(rules['roads'],previous['stats'])

def from_records(roads,base_stats,extra=None):
    parts=[];photo_index=PhotoIndex();counts=Counter();stats=Counter(base_stats);extra=extra or ExtensionIndex()
    bounds=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'))['bbox']
    region=transform(PROJECT.transform,box(*bounds))
    for road in roads:
        a=road['attributes'];line=transform(PROJECT.transform,LineString(road['geometry']))
        for part in road['parts']:
            part.pop('photo_observation',None);part.pop('paint_observation',None)
            if part.get('surface_source')=='KartaView dated photograph interpretation' and 'prior_surface' in part:
                part['surface']=part['prior_surface'];part['surface_source']=part['prior_surface_source']
            piece=substring(line,part['from_m'],min(line.length,part['to_m']));width=part['width_m'];offset=part.get('center_offset_m',0.)
            alignment=part.get('curb_alignment')
            path=LineString(alignment['centerline']) if alignment else piece.offset_curve(offset,join_style='mitre') if offset else piece
            if path.is_empty or path.geom_type!='LineString':path=piece
            if alignment and part['surface']=='unknown' and alignment.get('surface'):
                part['surface']=alignment['surface'];part['surface_source']='Mapped kerb corridor classification'
            photo=photo_index.match(road['id'],piece)
            if update_surface(road,part,photo):counts['photo_surface_upgraded_parts']+=1
            if photo:counts['photo_referenced_parts']+=1
            kind='sidewalk' if a.get('footway')=='sidewalk' else part['surface']
            polygon=shape(alignment['polygon']) if alignment else path.buffer(width*.5,cap_style='round',join_style='round',quad_segs=3)
            if alignment:counts['curb_aligned_parts']+=1
            parts.append({'geometry':polygon,'surface':kind,'road_id':road['id'],'line':path,'info':{
                'id':road['id'],'from_m':part['from_m'],'name':road['name'],'width_m':width,'lanes':a['lanes'],
                'direction':part['direction'],'direction_estimated':part['direction_estimated'],'maxspeed_kmh':a['maxspeed_kmh'],'car_access':a['car_access']}})
            if a['car_access'] and a['sidewalk'] in ('both','left','right'):
                sw=a['sidewalk_width_m'] or 1.5
                for sign in ((1,-1) if a['sidewalk']=='both' else (1,) if a['sidewalk']=='left' else (-1,)):
                    edge=path.offset_curve(sign*(width*.5+sw*.5),join_style='round')
                    if not edge.is_empty:parts.append({'geometry':edge.buffer(sw*.5,cap_style='flat',quad_segs=3),'surface':'sidewalk','road_id':road['id']})
            paint=paint_lines(path,width,a['lanes'],part['direction'],photo,a['bridge'] not in ('no','false','0') or a['tunnel'] not in ('no','false','0'))
            for geometry,paint_kind in paint:parts.append({'geometry':geometry.intersection(polygon),'surface':paint_kind,'road_id':road['id']})
            if paint:
                part['paint_observation']={'photo_id':photo['photo_id'],'date':photo['date'],'placement_estimated':True,'width_m':.12,'dash_m':3,'period_m':9}
                counts['photo_paint_parts']+=1
    medians=[transform(PROJECT.transform,shape(f['geometry'])) for f in json.loads((ROOT/'Data/raw/roads/cg_medians.geojson').read_text(encoding='utf-8'))['features'] if f.get('geometry')]+extra.medians
    for geometry in extra.curbs:parts.append({'geometry':geometry.buffer(.075,cap_style='flat',join_style='bevel'),'surface':'curb','road_id':None})
    for k in list(stats):
        if k.startswith('surface_') and k.endswith('_parts'):del stats[k]
    stats['surface_missing_m']=0
    for road in roads:
        line=transform(PROJECT.transform,LineString(road['geometry']))
        for part in road['parts']:
            stats['surface_'+part['surface']+'_parts']+=1
            if part['surface_source']=='missing':stats['surface_missing_m']+=substring(line,part['from_m'],min(line.length,part['to_m'])).intersection(region).length
    for k in list(stats):
        if k.startswith('photo_'):del stats[k]
    for k,v in counts.items():stats[k]=v
    stats['photo_surface_upgraded_parts']=sum(p['surface_source']=='KartaView dated photograph interpretation' for r in roads for p in r['parts'])
    return roads,parts,medians,stats
