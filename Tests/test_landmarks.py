import json,math,sys,unittest,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'Tools'))
from prepare_world import Frame,parse_osm

class LandmarkGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data=ROOT/'Data/generated';manifest=json.loads((data/'world.json').read_text(encoding='utf-8'));fidelity=manifest['landmark_fidelity']
        cls.malls=fidelity['via_shopping'];cls.chimneys=fidelity['chimneys'];cls.meshes={}
        for tile in manifest['tiles']:
            if 'sha256' not in tile:continue
            value=json.loads((data/tile['file']).read_text(encoding='utf-8'))
            for building in value['buildings']:
                if building['id'] in cls.malls+cls.chimneys:cls.meshes[building['id']]=(value['anchor'],building)
        cls.osm=ROOT/'Data/raw/industrial_barreiro.osm'

    def test_four_chimneys_at_real_osm_positions(self):
        expected={'node:5008618546','node:5008618547','node:5008618548','node:5008618549'}
        self.assertEqual(set(self.chimneys),expected)
        source=ET.parse(self.osm)
        for node in source.findall('node'):
            identity='node:'+node.get('id')
            if identity not in expected:continue
            anchor,mesh=self.meshes[identity];frame=Frame(*anchor)
            position=frame.local(float(node.get('lat')),float(node.get('lon')),anchor[2]);xs=[p[0] for p in mesh['vertices']];ys=[p[1] for p in mesh['vertices']]
            self.assertLess(math.hypot((min(xs)+max(xs))*.5-position[0],(min(ys)+max(ys))*.5-position[1]),.02)
            self.assertAlmostEqual(mesh['height_m'],60.);self.assertTrue(mesh['diameter_estimated'])

    def test_via_shopping_preserves_mapped_footprints_and_distinct_colors(self):
        self.assertEqual(len(self.malls),3);features,_,_=parse_osm(self.osm);shapes={feature['id']:feature['geometry'] for feature in features if feature['id'] in self.malls}
        for identity in self.malls:
            anchor,mesh=self.meshes[identity];frame=Frame(*anchor)
            expected=[frame.local(lat,lon,anchor[2]) for lon,lat in shapes[identity].exterior.coords]
            for axis in (0,1):
                self.assertAlmostEqual(min(p[axis] for p in expected),min(p[axis] for p in mesh['vertices']),delta=.10)
                self.assertAlmostEqual(max(p[axis] for p in expected),max(p[axis] for p in mesh['vertices']),delta=.10)
            self.assertGreater(len({tuple(color) for color in mesh['vertex_colors']}),5)
            self.assertEqual(len(mesh['vertex_colors']),len(mesh['vertices']))
            self.assertTrue(all(0<=i<len(mesh['vertices']) for i in mesh['indices']))

if __name__=='__main__':unittest.main()
