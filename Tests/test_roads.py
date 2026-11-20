import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Tools'))
sys.path.insert(0,str(ROOT/'Dependencies/python'))
from road_model import attributes,number,normalize_name,SurveyIndex
from prepare_roads import Ground
from shapely.geometry import Polygon,LineString
from shapely.strtree import STRtree
import numpy as np

class RoadsTests(unittest.TestCase):
    def test_attributes_keep_missing_data_explicit(self):
        a=attributes({'highway':'residential'})
        self.assertEqual(a['surface'],'unknown');self.assertIsNone(a['lanes']);self.assertIsNone(a['maxspeed_kmh'])
        self.assertTrue(a['width_estimated']);self.assertEqual(a['lane_markings'],'unknown')
    def test_direction_and_access(self):
        self.assertEqual(attributes({'highway':'residential','oneway':'-1'})['direction'],'reverse')
        self.assertEqual(attributes({'highway':'tertiary','junction':'roundabout'})['direction'],'forward')
        self.assertEqual(attributes({'highway':'motorway'})['direction'],'forward')
        self.assertEqual(attributes({'highway':'motorway','oneway':'no'})['direction'],'both')
        self.assertEqual(attributes({'highway':'residential','oneway':'no'})['direction'],'both')
        self.assertFalse(attributes({'highway':'footway'})['car_access'])
        self.assertFalse(attributes({'highway':'service','access':'private'})['car_access'])
    def test_units_and_invalid_values(self):
        self.assertAlmostEqual(number('40 mph',1,150),64.37376)
        self.assertEqual(number('6,5 m',.5,40),6.5)
        self.assertIsNone(number('signals',1,150));self.assertIsNone(number('40;60',1,150))
        self.assertIsNone(number('nan',.5,40));self.assertIsNone(attributes({'highway':'primary','lanes':'2.5'})['lanes'])
    def test_paved_is_not_asphalt_and_lane_count_is_not_paint(self):
        a=attributes({'highway':'residential','surface':'paved','lanes':'2','width':'7'})
        self.assertEqual(a['surface'],'paved');self.assertEqual(a['lane_markings'],'unknown')
        self.assertFalse(a['width_estimated']);self.assertEqual(a['width_m'],7)
    def test_name_matching(self):
        self.assertEqual(normalize_name('Rua Professora Josefina'),normalize_name('PROF. JOSEFINA'))
    def test_crossing_street_is_not_a_survey_match(self):
        s=SurveyIndex.__new__(SurveyIndex)
        s.geometries=[LineString([(5,-10),(5,10)])]
        s.records=[{'name':None,'surface':'asphalt'}];s.tree=STRtree(s.geometries)
        self.assertIsNone(s.match(LineString([(0,0),(10,0)]),'Main Street'))
    def test_ground_clipping_respects_height_holes_and_winding(self):
        points=[[0,0,0],[10,0,2],[0,10,3],[10,10,5]]
        g=Ground({'anchor':[-19.97,-44.04,900],'sections':[{'vertices':points,'indices':[0,2,1,1,2,3]}]})
        polygon=Polygon([(1,1),(9,1),(9,9),(1,9)],holes=[[(4,4),(6,4),(6,6),(4,6)]])
        s=g.section(polygon,'asphalt');v=np.asarray(s['vertices']);indices=np.asarray(s['indices']).reshape(-1,3)
        self.assertTrue(np.allclose(v[:,2],v[:,0]*.2+v[:,1]*.3+.025,atol=1e-5))
        total=0
        for tri in indices:
            a,b,c=v[tri,:2];ab=b-a;ac=c-a;cross=ab[0]*ac[1]-ab[1]*ac[0]
            self.assertLess(cross,0);total+=abs(cross)*.5
            self.assertTrue(polygon.covers(Polygon([a,b,c]).representative_point()))
        self.assertAlmostEqual(total,polygon.area,places=4)
    def test_invalid_projected_polygon_is_repaired(self):
        g=Ground({'anchor':[-19.97,-44.04,900],'sections':[{'vertices':[[0,0,0],[10,0,0],[0,10,0],[10,10,0]],'indices':[0,2,1,1,2,3]}]})
        bowtie=Polygon([(1,1),(9,9),(1,9),(9,1)])
        self.assertFalse(bowtie.is_valid)
        s=g.section(bowtie,'unknown')
        self.assertGreater(len(s['indices']),0)
        v=np.asarray(s['vertices']);triangles=v[np.asarray(s['indices']).reshape(-1,3),:2]
        self.assertAlmostEqual(sum(abs(np.linalg.det(np.array([t[1]-t[0],t[2]-t[0]])))*.5 for t in triangles),32.,places=4)
    def test_rounding_does_not_emit_degenerate_ears(self):
        g=Ground({'anchor':[-19.97,-44.04,900],'sections':[{'vertices':[[0,0,0],[10,0,0],[0,10,0],[10,10,0]],'indices':[0,2,1,1,2,3]}]})
        polygon=Polygon([(1,1),(9,1),(9,9),(8.000000001,8),(8,8.000000001),(1,9)])
        s=g.section(polygon,'unknown');v=np.asarray(s['vertices'])
        for t in v[np.asarray(s['indices']).reshape(-1,3),:2]:
            a,b=t[1]-t[0],t[2]-t[0]
            self.assertGreater(abs(a[0]*b[1]-a[1]*b[0]),1e-8)
