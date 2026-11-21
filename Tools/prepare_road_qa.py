"""Pick real unobstructed pavement triangles nearest the player's start for render QA."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
import numpy as np
from pyproj import Transformer
from shapely.geometry import MultiPoint,Point
from shapely.strtree import STRtree
from prepare_world import Frame,ecef
from prepare_roads import write

def prepare():
    root=ROOT/'Data/generated';world=json.loads((root/'world.json').read_text(encoding='utf-8'))
    spawn=json.loads((ROOT/'Config/start_location.json').read_text(encoding='utf-8'))
    start=ecef(spawn['latitude'],spawn['longitude'],spawn['altitude_ellipsoid_m'])
    inverse=Transformer.from_crs(4978,4979,always_xy=True);best={}
    wanted={'asphalt','concrete','pavers','cobble','gravel','dirt','unpaved','paved','unknown','curb','sidewalk','paint_white','paint_yellow'}
    for entry in world['tiles']:
        road=json.loads((root/entry['road_file']).read_bytes());frame=Frame(*road['anchor']);ground=None;tree=None
        for section in road['sections']:
            kind=section['kind']
            if kind not in wanted:continue
            vertices=np.asarray(section['vertices']);triangles=vertices[np.asarray(section['indices']).reshape(-1,3)]
            a=triangles[:,1,:2]-triangles[:,0,:2];b=triangles[:,2,:2]-triangles[:,0,:2]
            minimum_area=.005 if kind in ('curb','paint_white','paint_yellow') else .5 if kind=='sidewalk' else 3.
            selected=np.where(abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>minimum_area*2)[0]
            if not len(selected):continue
            centers=triangles[selected].mean(axis=1);points=centers@frame.basis+frame.origin;distances=np.linalg.norm(points-start,axis=1)
            for index in np.argsort(distances):
                distance=float(distances[index])
                if kind in best and distance>=best[kind]['distance_m']:break
                if ground is None:
                    ground=json.loads((root/entry['file']).read_bytes())
                    footprints=[MultiPoint([(v[0],v[1]) for v in b['vertices']]).convex_hull for b in ground['buildings']]
                    tree=STRtree(footprints)
                center=centers[index]
                if len(tree.query(Point(center[:2]),predicate='dwithin',distance=3)):continue
                lon,lat,height=inverse.transform(*points[index])
                best[kind]={'kind':kind,'geo':[lat,lon,height],'tile':entry['id'],'distance_m':distance};break
    # Four distinct samples plus the neutral unknown surface; avoid test views of every rare category.
    order=['unknown','paved','asphalt','concrete','dirt','curb','sidewalk','paint_white','paint_yellow']
    samples=[best[k] for k in order if k in best]
    write(root/'road_qa.json',{'samples':samples,'selection':'Nearest compiled triangle: >3m2 pavement, >0.5m2 sidewalk, >0.005m2 narrow curb/paint; >=3m from building hulls. QA only.'})
    print(json.dumps(samples,indent=2))

if __name__=='__main__':prepare()
