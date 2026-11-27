"""Regression checks for physical voids, altitude transitions and tile seams."""
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np
from shapely.geometry import LineString,box,Polygon
from connection_model import bounded_profile,joined_profile
from connection_mesh import corridor
from prepare_connections import clip_triangle,subtract_section

class ConnectionTests(unittest.TestCase):
    def test_approach_correction_cannot_amplify_downhill(self):
        d=np.arange(0,301,10,dtype=float);base=1000-d*.3
        result=bounded_profile(d,base,[(0,1006)],.1)
        self.assertLessEqual(max(result-base),6.00001)
        np.testing.assert_allclose(result[d>=60],base[d>=60])
        self.assertEqual(result[0],1006)
    def test_portal_transition_returns_to_original_ground(self):
        d=np.arange(0,101,dtype=float);base=np.full(len(d),900.)
        result=bounded_profile(d,base,[(0,894)],.1)
        self.assertEqual(result[0],894);self.assertEqual(result[-1],900)
        self.assertLessEqual(max(abs(np.diff(result))),.10000001)
    def test_conflicting_portals_are_rejected(self):
        with self.assertRaises(ValueError):bounded_profile(np.array([0.,10.]),np.array([900.,900.]),[(0,906),(10,894)],.1)
    def test_conflicting_design_grades_still_join_every_fixed_node(self):
        d=np.arange(0,101,dtype=float);base=900-d*.05
        controls=[(20,904),(30,896)]
        h=joined_profile(d,base,controls,.2)
        for at,z in controls:self.assertAlmostEqual(h[int(at)],z)
        self.assertAlmostEqual(h[-1],base[-1]);self.assertTrue(np.isfinite(h).all())
    def test_laser_ground_is_not_mistaken_for_an_elevated_deck(self):
        from connection_evidence import Evidence
        class GroundOnly:
            indices={'MDS':{}}
            def ground(self,x,y):return {'height_m':100}
            def surface(self,x,y,tangent,width):return {'height_m':100,'year':2015}
        e=Evidence.__new__(Evidence);e.lidar=GroundOnly();e.styles={};e.queries=[]
        self.assertIsNone(e.deck('way:1',LineString([(0,0),(50,0)]),2))
    def test_dated_roof_reference_keeps_roof_to_floor_conversion_estimated(self):
        from connection_evidence import Evidence
        class Roof:
            indices={'MDS':{}}
            def ground(self,x,y):return {'height_m':100}
            def surface(self,x,y,tangent,width):return {'height_m':108+x*.01,'year':2015}
        e=Evidence.__new__(Evidence);e.lidar=Roof();e.styles={'way:1':[{'style_family':'green_enclosed','photo_id':'test'}]};e.queries=[]
        result=e.deck('way:1',LineString([(0,0),(50,0)]),2)
        self.assertTrue(result['estimated']);self.assertTrue(result['roof_correction_estimated'])
        self.assertAlmostEqual(result['slope'],.01)
        for sample in result['samples']:self.assertAlmostEqual(sample['height_m'],105.7+sample['distance_m']*.01)
    def test_joint_height_design_respects_grades_shared_nodes_and_lower_passage(self):
        from connection_heights import fit_network
        class Ground:
            def height(self,x,y):return 900.
        def profile(identity,line,h,kind):
            length=line.length
            return {'id':identity,'line':line,'distance':np.array([0.,length]),'height':np.array(h,dtype=float),
                'base':np.array([900.,900.]),'kind':kind,'record':{'attributes':{'car_access':True},'tags':{}},'vertical_source':'test estimate'}
        bridge=profile('bridge',LineString([(-10,0),(10,0)]),[902,902],'bridge')
        lower=profile('lower',LineString([(0,-10),(0,10)]),[900,900],'approach')
        access=profile('access',LineString([(10,0),(50,0)]),[902,900],'approach')
        bridge['crossings']=[{'upper':'bridge','lower':'lower','point':[0,0],'clearance_estimated_m':5.5}]
        profiles={p['id']:p for p in (bridge,lower,access)}
        ways={'bridge':{'nodes':[1,2]},'lower':{'nodes':[3,4]},'access':{'nodes':[2,5]}}
        nodes={1:(-10,0),2:(10,0),3:(0,-10),4:(0,10),5:(50,0)}
        incident={1:['bridge'],2:['bridge','access'],3:['lower'],4:['lower'],5:['access']}
        report=fit_network(profiles,ways,nodes,incident,Ground());self.assertTrue(report['success'],report)
        self.assertAlmostEqual(bridge['height'][-1],access['height'][0])
        self.assertGreaterEqual(float(np.mean(bridge['height'])-np.mean(lower['height'])),6-1e-6)
        self.assertLessEqual(abs(np.diff(bridge['height'])[0])/20,.120001)
        self.assertLessEqual(abs(np.diff(access['height'])[0])/40,.300001)
    def test_tile_clip_keeps_vertical_wall_and_interpolates_height(self):
        faces=clip_triangle([(0,0,0),(10,0,0),(10,0,10)],box(2,-1,8,1))
        self.assertTrue(faces)
        for f in faces:
            self.assertTrue(all(2-1e-6<=p[0]<=8+1e-6 for p in f))
            self.assertGreater(np.linalg.norm(np.cross(f[1]-f[0],f[2]-f[0])),0)
    def test_tunnel_has_floor_roof_and_an_actual_terrain_void(self):
        p={'line':LineString([(0,0),(30,0)]),'distance':[0,30],'height':[895,895],'base':[901,901],
            'kind':'tunnel','clearance_m':5.3,'record':{'tags':{},'attributes':{'width_m':6,'surface':'asphalt'}}}
        m=corridor(p);self.assertGreater(m['hole'].area,170)
        self.assertTrue(m['floor'].indices);self.assertTrue(m['body'].indices)
        z=np.asarray(m['body'].vertices)[:,2]
        self.assertTrue(np.any(np.isclose(z,900.3)));self.assertTrue(np.any(np.isclose(z,901)))
        self.assertTrue(np.allclose(np.asarray(m['floor'].vertices)[:,2],895.025))
    def test_cut_ground_does_not_leave_a_triangle_over_the_void(self):
        section={'kind':'terrain','color':[50,80,30],'vertices':[[0,0,0],[10,0,0],[10,10,0],[0,10,0]],'indices':[0,2,1,0,3,2]}
        hole=box(4,0,6,10);result=subtract_section(section,hole)
        faces=np.asarray(result['vertices'])[np.asarray(result['indices']).reshape(-1,3)]
        area=sum(Polygon(f[:,:2]).area for f in faces)
        self.assertAlmostEqual(area,80)
        for f in faces:self.assertLess(Polygon(f[:,:2]).intersection(hole).area,1e-7)
    def test_stairs_create_risers_not_just_a_sloped_texture(self):
        p={'line':LineString([(0,0),(6,0)]),'distance':[0,6],'height':[0,3],'base':[0,3],
            'kind':'stairs','record':{'tags':{'step_count':'18','handrail':'yes'},'attributes':{'width_m':2,'surface':'concrete'}}}
        m=corridor(p);heights=np.unique(np.round(np.asarray(m['floor'].vertices)[:,2],5))
        self.assertEqual(len(heights),18);self.assertTrue(m['rails'].indices)
        self.assertGreater(m['hole'].area,11)
    def test_adjacent_tiles_share_the_exact_clipped_edge(self):
        points=[(-1,-1,0),(1,-1,2),(0,1,1)]
        a=clip_triangle(points,box(-2,-2,0,2));b=clip_triangle(points,box(0,-2,2,2))
        edge=lambda faces:{tuple(np.round(p,7)) for f in faces for p in f if abs(p[0])<1e-7}
        self.assertEqual(edge(a),edge(b));self.assertGreaterEqual(len(edge(a)),2)
    def test_mapped_stair_turn_has_a_level_landing(self):
        from connection_mesh import stair_schedule
        line=LineString([(0,0),(10,0),(10,10)])
        distances,floor,landings=stair_schedule(line,0,4,2,{})
        self.assertEqual(len(landings),1)
        self.assertAlmostEqual(floor(9.5),floor(10.5))
        self.assertTrue(any(abs(x-10)<1e-8 for x in distances))
    def test_elevated_pedestrian_ramp_does_not_fill_the_lower_passage(self):
        p={'line':LineString([(0,0),(20,0)]),'distance':[0,20],'height':[6,6],'base':[0,0],
            'kind':'approach','record':{'tags':{},'attributes':{'width_m':1.8,'surface':'concrete','car_access':False}}}
        m=corridor(p);self.assertGreaterEqual(min(np.asarray(m['body'].vertices)[:,2]),5.81)
        self.assertTrue(m['rails'].indices)
    def test_tiny_compiled_tile_edge_rounding_is_not_missing_terrain(self):
        from connection_model import face_height
        from shapely.geometry import Point
        from shapely.strtree import STRtree
        faces=np.array([[[0.,0,100],[10,0,110],[0,10,100]]]);tree=STRtree([Polygon(f[:,:2]) for f in faces])
        self.assertAlmostEqual(face_height(faces,tree,Point(-.00001,5)),99.99999)
        self.assertIsNone(face_height(faces,tree,Point(-.1,5)))
    def test_parallel_narrow_ramps_preserve_explicit_widths(self):
        from connection_widths import constrain_parallel_flights
        def profile(identity,y,z,estimated):
            return {'id':identity,'kind':'approach','line':LineString([(0,y),(20,y)]),'distance':[0,20],'height':[z,z],
                'record':{'attributes':{'width_m':1.8,'width_estimated':estimated,'car_access':False}}}
        a,b=profile('a',0,0,True),profile('b',1.25,2,True)
        self.assertEqual(constrain_parallel_flights([a,b]),2)
        self.assertAlmostEqual(a['corridor_width_m'],1.13)
        explicit=profile('c',0,0,False);constrain_parallel_flights([explicit,b]);self.assertNotIn('corridor_width_m',explicit)
    def test_car_approach_keeps_the_approved_displaced_pavement_outline(self):
        from connection_approaches import outline
        from road_model import PROJECT,UNPROJECT
        from shapely.geometry import mapping,Point
        x,y=PROJECT.transform(-44,-20);poly=box(x,y+2,x+20,y+9)
        p={'line':LineString([(x,y),(x+20,y)])}
        road={'geometry':[UNPROJECT.transform(x,y),UNPROJECT.transform(x+20,y)],'attributes':{},
            'parts':[{'from_m':0,'to_m':20,'width_m':7,'center_offset_m':5.5,'curb_alignment':{'polygon':mapping(poly)}}]}
        result=outline(p,road);self.assertAlmostEqual(result.symmetric_difference(poly).area,0,places=5)
        self.assertFalse(result.covers(Point(x+10,y)));self.assertTrue(result.covers(Point(x+10,y+5)))

if __name__=='__main__':unittest.main()
