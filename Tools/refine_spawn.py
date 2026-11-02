"""Put both player and car on the same actual drivable OSM way.
Reprojects manifest centers after choosing this origin; tile-local meshes stay valid.
"""
import json,math
from prepare_world import parse_osm,Elevation,Frame,road_width,ROOT
from shapely.geometry import LineString,Point
def refine():
 features,_,_=parse_osm(ROOT/'Data/raw/industrial_barreiro.osm');target=Point(-44.0260789*104600,-19.9559842*110700)
 choices=[]
 for f in features:
  t=f['tags']
  if t.get('highway') not in ('residential','primary','secondary','tertiary','unclassified','service','trunk') or road_width(t)<5:continue
  line=LineString([(lon*104600,lat*110700) for lon,lat in f['geometry'].coords])
  if line.length<30:continue
  choices.append((line.distance(target),f,line))
 _,feature,line=min(choices,key=lambda v:v[0]);distance=line.project(target);distance=max(12,min(line.length-12,distance));player=line.interpolate(distance);car=line.interpolate(distance+10)
 elevation=Elevation()
 def geo(p):
  lat=p.y/110700;lon=p.x/104600;return [lat,lon,elevation.height(lat,lon)]
 spawn=geo(player);vehicle=geo(car);frame=Frame(*spawn)
 p=ROOT/'Data/generated/world.json';world=json.loads(p.read_text(encoding='utf-8'));world['spawn']=spawn;world['vehicle_spawn']=vehicle;world['spawn_osm_way']=feature['id'];world['spawn_road_name']=feature['tags'].get('name','')
 for tile in world['tiles']:tile['center']=frame.local(*tile['anchor']).tolist()
 p.write_text(json.dumps(world,indent=2,ensure_ascii=False),encoding='utf-8')
 c=ROOT/'Config/start_location.json';config=json.loads(c.read_text());config.update(latitude=spawn[0],longitude=spawn[1],altitude_ellipsoid_m=spawn[2],vehicle_latitude=vehicle[0],vehicle_longitude=vehicle[1],vehicle_altitude_ellipsoid_m=vehicle[2],spawn_osm_way=feature['id'],spawn_road_name=world['spawn_road_name'])
 direction=frame.local(*vehicle);config['vehicle_yaw_degrees']=math.degrees(math.atan2(direction[1],direction[0]));c.write_text(json.dumps(config,indent=2,ensure_ascii=False),encoding='utf-8')
 print('Player/car on real road:',world['spawn_road_name'],feature['id'],flush=True)
if __name__=='__main__':refine()
