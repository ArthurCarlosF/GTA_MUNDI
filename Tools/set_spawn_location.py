"""Set exact requested WGS84 coordinates without regenerating municipal tiles."""
import argparse
import json
import math
from datetime import datetime
from prepare_world import ROOT, Frame, Elevation, key, parse_osm, road_width, np
from shapely.geometry import LineString, Point


def surface_height(lat, lon, elevation, allowed=('terrain', 'roads')):
    tile_path = ROOT/f'Data/generated/tiles/{key(lat,lon)[0]}_{key(lat,lon)[1]}.json'
    tile = json.loads(tile_path.read_text(encoding='utf-8'))
    frame = Frame(*tile['anchor'])
    height = elevation.height(lat, lon)
    q = frame.local(lat, lon, height)
    hits = []
    for section in tile['sections']:
        if section['kind'] not in allowed:
            continue
        vertices = np.asarray(section['vertices'])
        triangles = np.asarray(section['indices']).reshape(-1, 3)
        a, b, c = (vertices[triangles[:, i]] for i in range(3))
        den = (b[:,1]-c[:,1])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,1]-c[:,1])
        valid = abs(den) > 1e-8
        wa = np.divide((b[:,1]-c[:,1])*(q[0]-c[:,0])+(c[:,0]-b[:,0])*(q[1]-c[:,1]), den,
                       out=np.full_like(den, -10), where=valid)
        wb = np.divide((c[:,1]-a[:,1])*(q[0]-c[:,0])+(a[:,0]-c[:,0])*(q[1]-c[:,1]), den,
                       out=np.full_like(den, -10), where=valid)
        wc = 1-wa-wb
        mask = valid & (wa >= -1e-6) & (wb >= -1e-6) & (wc >= -1e-6)
        hits.extend((height+wa*a[:,2]+wb*b[:,2]+wc*c[:,2]-q[2])[mask].tolist())
    if not hits:
        raise ValueError('Coordinate has no compiled terrain surface')
    return max(hits)


def set_spawn(lat, lon):
    world_path = ROOT/'Data/generated/world.json'
    config_path = ROOT/'Config/start_location.json'
    world = json.loads(world_path.read_text(encoding='utf-8'))
    config = json.loads(config_path.read_text(encoding='utf-8'))
    # Verify coverage before changing any file. Tiles use absolute geodetic anchors.
    elevation = Elevation()
    height = surface_height(lat, lon, elevation)
    features, _, _ = parse_osm(ROOT/'Data/raw/industrial_barreiro.osm')
    target = Point(lon*104600, lat*110700)
    candidates = []
    for feature in features:
        tags = feature['tags']
        if tags.get('highway') not in ('residential','primary','secondary','tertiary','unclassified','service','living_street'):
            continue
        if tags.get('access') in ('no', 'private') or road_width(tags) < 4:
            continue
        line = LineString([(x*104600,y*110700) for x,y in feature['geometry'].coords])
        if line.length > 35:
            candidates.append((line.distance(target),feature,line))
    distance, road, line = min(candidates, key=lambda value:value[0])
    along = line.project(target)
    car_at = along+12 if along+20 < line.length else along-12
    car_at = min(line.length-5, max(5, car_at))
    car = line.interpolate(car_at)
    ahead = line.interpolate(min(line.length, car_at+2))
    vehicle_lat, vehicle_lon = car.y/110700, car.x/104600
    vehicle_height = surface_height(vehicle_lat,vehicle_lon,elevation)
    yaw = math.degrees(math.atan2(ahead.y-car.y,ahead.x-car.x))
    spawn = [lat,lon,height]
    vehicle = [vehicle_lat,vehicle_lon,vehicle_height]
    frame = Frame(*spawn)
    backup = ROOT/'Data/raw/spawn_backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup.mkdir(parents=True)
    (backup/'world.json').write_bytes(world_path.read_bytes())
    (backup/'start_location.json').write_bytes(config_path.read_bytes())
    world.update(spawn=spawn, vehicle_spawn=vehicle, spawn_osm_way=road['id'],
                 spawn_road_name=road['tags'].get('name',''), spawn_exact_coordinates=True)
    for tile in world['tiles']:
        tile['center'] = frame.local(*tile['anchor']).tolist()
    config.update(configured=True, latitude=lat, longitude=lon, altitude_ellipsoid_m=height,
                  spawn_description='Exact WGS84 coordinates requested by user; height sampled from compiled collision terrain',
                  vehicle_latitude=vehicle_lat,vehicle_longitude=vehicle_lon,
                  vehicle_altitude_ellipsoid_m=vehicle_height,vehicle_yaw_degrees=yaw,
                  spawn_osm_way=road['id'],spawn_road_name=world['spawn_road_name'],
                  spawn_road_distance_m=distance,spawn_exact_coordinates=True)
    world_path.write_text(json.dumps(world,indent=2,ensure_ascii=False),encoding='utf-8')
    config_path.write_text(json.dumps(config,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(config,ensure_ascii=False,indent=2))
    print('Previous origin preserved in',backup)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('latitude',type=float)
    parser.add_argument('longitude',type=float)
    args = parser.parse_args()
    set_spawn(args.latitude,args.longitude)
