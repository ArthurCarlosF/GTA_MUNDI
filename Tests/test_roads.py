import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Tools'))
sys.path.insert(0,str(ROOT/'Dependencies/python'))
from road_model import attributes,number,normalize_name,SurveyIndex
from prepare_roads import Ground
from road_extensions import ExtensionIndex
from road_photo_model import PhotoIndex,update_surface,paint_lines,speed_observations
from shapely.geometry import Polygon,LineString,Point
from shapely.strtree import STRtree
import numpy as np

class RoadsTests(unittest.TestCase):
    def test_generic_photo_paving_only_resolves_an_unknown_surface(self):
        photo={'photo_id':'x','way_id':'1','date':'2019-01-01','lat':0,'lon':0,'surface':'paved','scope':'local'}
        road={'attributes':{'surface':'unknown'}};part={'surface':'unknown','surface_source':'missing','survey':None}
        self.assertTrue(update_surface(road,part,photo));self.assertEqual(part['surface'],'paved')
        part={'surface':'concrete','surface_source':'PBH','survey':None}
        self.assertFalse(update_surface(road,part,photo));self.assertEqual(part['surface'],'concrete')
    def test_historical_speed_sign_is_a_point_not_a_way_rule(self):
        photo={'photo_id':'x','way_id':'1','date':'2019-01-01','lat':-20,'lon':-44,'speed_sign_kmh':50}
        official={'provider':'PBH enforcement location','maxspeed_kmh':60}
        points=speed_observations([official],[photo])
        self.assertEqual(len(points),2);self.assertTrue(points[1]['position_estimated']);self.assertEqual(points[1]['date'],'2019-01-01')
        self.assertEqual(speed_observations(points,[photo]),points)
        self.assertEqual(speed_observations([official],[{**photo,'speed_sign_kmh':500}]),[official])
    def test_photo_observation_is_local_and_same_way_only(self):
        p=PhotoIndex.__new__(PhotoIndex);p.by_way={'way:1':[(Point(10,0),{'photo_id':'x'})]}
        self.assertIsNotNone(p.match('way:1',LineString([(0,0),(20,0)])))
        self.assertIsNone(p.match('way:2',LineString([(0,0),(20,0)])))
        self.assertIsNone(p.match('way:1',LineString([(100,0),(120,0)])))
    def test_photo_does_not_override_newer_or_explicit_surface(self):
        photo={'photo_id':'x','way_id':'1','date':'2020-01-01','lat':0,'lon':0,'surface':'asphalt','scope':'local'}
        road={'attributes':{'surface':'unknown'}}
        part={'surface':'concrete','surface_source':'PBH','survey':{'survey_date':'2023-01-01'}}
        self.assertFalse(update_surface(road,part,photo));self.assertEqual(part['surface'],'concrete')
        part['survey']['survey_date']='2010-01-01';self.assertTrue(update_surface(road,part,photo));self.assertEqual(part['prior_surface'],'concrete')
        road['attributes']['surface']='concrete';part['surface']='concrete';self.assertFalse(update_surface(road,part,photo))
    def test_lane_paint_requires_photo_evidence_and_usable_lane_count(self):
        line=LineString([(0,0),(30,0)])
        self.assertFalse(paint_lines(line,6,2,'forward',None))
        self.assertFalse(paint_lines(line,6,None,'forward',{'white_dashed_visible':True}))
        self.assertFalse(paint_lines(line,6,2,'forward',{'white_dashed_visible':True},True))
        self.assertTrue(paint_lines(line,6,2,'forward',{'white_dashed_visible':True}))
    def test_directed_roads_do_not_merge_opposite_carriageways(self):
        s=ExtensionIndex.__new__(ExtensionIndex)
        s.flow=[LineString([(0,0),(20,0)]),LineString([(20,4),(0,4)])]
        s.flow_records=[{'name':'MAIN','source_id':'1'},{'name':'MAIN','source_id':'2'}];s.flow_tree=STRtree(s.flow)
        self.assertIsNone(s.direction(LineString([(0,0),(20,0)]),'Main'))
        s.flow[1]=LineString([(20,.2),(0,.2)]);s.flow_tree=STRtree(s.flow)
        self.assertEqual(s.direction(LineString([(0,0),(20,0)]),'Main')['direction'],'both')
        self.assertIsNone(s.direction(LineString([(10,-10),(10,10)]),'Main'))
    def test_mixed_lane_styles_do_not_become_all_dashed(self):
        line=LineString([(0,0),(30,0)])
        self.assertFalse(paint_lines(line,9,3,'forward',{'white_dashed_visible':True,'mixed_white_lane_styles':True}))
        single=paint_lines(line,6,2,'both',{'yellow_center_single_visible':True})
        self.assertEqual(len(single),1);self.assertAlmostEqual(single[0][0].area,3.6)
        self.assertFalse(paint_lines(line,6,2,'forward',{'yellow_center_single_visible':True}))
    def test_curbs_derive_width_and_offset_with_provenance(self):
        s=ExtensionIndex.__new__(ExtensionIndex)
        s.curbs=[LineString([(-4,-5),(-4,45)]),LineString([(2,-5),(2,45)])]
        s.curb_sources=[{'provider':'survey','source_id':'1','surface':'paved'},{'provider':'survey','source_id':'2','surface':'paved'}];s.curb_tree=STRtree(s.curbs)
        result=s.width(LineString([(0,0),(0,40)]));self.assertEqual(result['width_m'],6);self.assertEqual(result['center_offset_m'],1)
        self.assertTrue(result['estimated']);self.assertEqual(result['surface'],'paved');self.assertEqual(len(result['sources']),4)
        s.curb_sources[1]['surface']=None
        self.assertIsNone(s.width(LineString([(0,0),(0,40)]))['surface'])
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
            self.assertLess(a[0]*b[1]-a[1]*b[0],-1e-8)
