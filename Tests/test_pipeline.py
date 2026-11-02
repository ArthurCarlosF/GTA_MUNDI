import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Tools'))
from geoworld import convert
from world_cache import WorldCache
from download_region import expanded_bounds
class PipelineTests(unittest.TestCase):
 def test_import(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'sample.osm';p.write_text('<osm><node id="1" lat="0" lon="0"/><node id="2" lat="0" lon=".001"/><node id="3" lat=".001" lon=".001"/><way id="1"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/></way><way id="2"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/><tag k="building" v="yes"/></way></osm>')
   r=convert(p);self.assertEqual(len(r['segments']),1);self.assertEqual(len(r['buildings']),1);self.assertTrue(r['buildings'][0]['height_estimated']);self.assertEqual(r['buildings'][0]['height_m'],9)
 def test_missing_nodes(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'sample.osm';p.write_text('<osm><way id="1"><nd ref="404"/><tag k="highway" v="road"/></way></osm>');r=convert(p);self.assertEqual(len(r['warnings']),1);self.assertFalse(r['segments'])
 def test_tiles_and_persistence(self):
  with tempfile.TemporaryDirectory() as d:
   c=WorldCache(d);a=c.expand(-19.9,-44.1,250);b=c.expand(-19.9,-44.1,1000);self.assertTrue(a<b)
   added,removed=c.update(a);self.assertEqual(added,a);self.assertFalse(removed)
   added,removed=c.update(b);self.assertEqual(added,b-a)
   c.save(next(iter(a)),{'removed_buildings':['osm:42']});self.assertEqual(WorldCache(d).read(next(iter(a)))['removed_buildings'],['osm:42'])
   added,removed=c.update(set());self.assertEqual(removed,b)
 def test_negative_boundary(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(WorldCache(d).key(-.0001,-.0001),(-1,-1))
 def test_radius_validation(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):WorldCache(d).expand(0,0,-1)
 def test_expansion_preserves_previous_coverage(self):
  previous=(-44.1,-20.05,-43.99,-19.93);b=expanded_bounds(1000,-19.96,-44.02,previous);self.assertEqual(b,previous)
  b=expanded_bounds(12000,-19.96,-44.02,previous);self.assertLess(b[0],previous[0]);self.assertLess(b[1],previous[1]);self.assertGreater(b[2],previous[2]);self.assertGreater(b[3],previous[3])
  with self.assertRaises(ValueError):expanded_bounds(0,-19,-44)
if __name__=='__main__':unittest.main()
