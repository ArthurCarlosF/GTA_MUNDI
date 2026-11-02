import sys,unittest,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Tools'))
sys.path.insert(0,str(ROOT/'Dependencies/python'))
import numpy as np
from pyproj import Transformer
from prepare_world import Frame,ecef,Elevation,parse_osm
class GeodataTests(unittest.TestCase):
 def test_reference_against_proj(self):
  transform=Transformer.from_crs('EPSG:4979','EPSG:4978',always_xy=True)
  for lat,lon,h in [(-19.95,-44.02,850),(0,0,0),(89,170,1e7),(-80,-179,-100)]:
   self.assertLess(np.linalg.norm(ecef(lat,lon,h)-transform.transform(lon,lat,h)),1e-6)
 def test_real_source_landmarks(self):
  features,places,warnings=parse_osm(ROOT/'Data/raw/industrial_barreiro.osm')
  names={p['name'] for p in places}
  for name in ['Itaú Power Shopping','ViaShopping Barreiro','Lindeia','Tirol','Jatobá','Cidade Industrial']:self.assertIn(name,names)
  self.assertGreater(sum('highway' in f['tags'] for f in features),1000)
  self.assertEqual(len({f['id'] for f in features}),len(features))
 def test_vertical_datum_and_dem_seams(self):
  e=Elevation();h=e.height(-19.97,-44.03);self.assertTrue(700<h<1200)
  self.assertLess(abs(e.height(-20.0000001,-44.03)-e.height(-19.9999999,-44.03)),.1)
  self.assertLess(abs(e.height(-19.97,-44.0000001)-e.height(-19.97,-43.9999999)),.1)
 def test_compiled_neighbor_seams(self):
  tiles=ROOT/'Data/generated/tiles';files=list(tiles.glob('*.json'));self.assertTrue(files)
  edges={}
  for p in files:
   y,x=map(int,p.stem.split('_'));a=json.loads(p.read_text());f=Frame(*a['anchor']);v=np.asarray(a['sections'][0]['vertices']).reshape(33,33,3)
   def absolute(points):return points@f.basis+f.origin
   edges[(y,x)]=(absolute(v[:,0]),absolute(v[:,-1]),absolute(v[0,:]),absolute(v[-1,:]))
  maximum=0;count=0
  for (y,x),edge in edges.items():
   for neighbor,side,other in [((y,x+1),1,0),((y+1,x),3,2)]:
    if neighbor in edges:maximum=max(maximum,float(np.max(np.linalg.norm(edge[side]-edges[neighbor][other],axis=1))));count+=1
  self.assertGreater(count,0);self.assertLess(maximum,.0001)
  print(f'\nVerified {count} complete tile boundaries; max ECEF gap {maximum:.9f} m')
 def test_mesh_indices_and_unique_buildings(self):
  seen=set()
  for p in (ROOT/'Data/generated/tiles').glob('*.json'):
   data=json.loads(p.read_text())
   for s in data['sections']+data['buildings']:
    self.assertEqual(len(s['indices'])%3,0)
    self.assertTrue(all(0<=i<len(s['vertices']) for i in s['indices']))
    if 'id' in s:self.assertNotIn(s['id'],seen);seen.add(s['id'])
  self.assertTrue(seen)
 def test_manifest_and_spawn_consistency(self):
  world=json.loads((ROOT/'Data/generated/world.json').read_text(encoding='utf-8'));config=json.loads((ROOT/'Config/start_location.json').read_text(encoding='utf-8'))
  self.assertTrue(config['configured']);self.assertEqual(world['spawn'],[config['latitude'],config['longitude'],config['altitude_ellipsoid_m']])
  self.assertEqual(len(world['tiles']),len(list((ROOT/'Data/generated/tiles').glob('*.json'))))
  names={p['name'] for p in world['landmarks']}
  self.assertTrue({'Itaú Power Shopping','ViaShopping Barreiro','Lindeia','Tirol','Jatobá'}<=names)
  self.assertTrue(world.get('spawn_osm_way'))
if __name__=='__main__':unittest.main()
