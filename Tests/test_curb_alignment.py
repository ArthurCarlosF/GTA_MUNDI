import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
from shapely.geometry import LineString,shape
from curb_alignment import CurbCorridorIndex,ClosedCurbBlocks,eligible
class CurbAlignmentTests(unittest.TestCase):
    def test_generated_surface_uses_recovered_outline_not_old_buffer(self):
        import json,tempfile
        from unittest.mock import patch
        from types import SimpleNamespace
        from shapely.geometry import box,Point
        from road_model import PROJECT,UNPROJECT
        from road_photo_model import from_records
        x,y=PROJECT.transform(-44,-20)
        polygon=box(x,y+2,x+20,y+9)
        road={'id':'way:1','name':'Regression','geometry':[UNPROJECT.transform(x,y),UNPROJECT.transform(x+20,y)],
            'attributes':{'surface':'unknown','lanes':2,'maxspeed_kmh':None,'car_access':True,'sidewalk':'unknown','bridge':'no','tunnel':'no'},
            'parts':[{'from_m':0,'to_m':20,'width_m':7,'center_offset_m':5.5,'surface':'unknown','surface_source':'missing','survey':None,
                'direction':'both','direction_estimated':True,'curb_alignment':{'polygon':__import__('shapely').geometry.mapping(polygon),
                    'centerline':[(x,y+5.5),(x+20,y+5.5)],'surface':'paved'}}]}
        with tempfile.TemporaryDirectory(prefix='gta_curb_regression_') as directory:
            root=Path(directory);(root/'Data/generated').mkdir(parents=True);(root/'Data/raw/roads').mkdir(parents=True)
            (root/'Data/generated/world.json').write_text(json.dumps({'bbox':[-44.1,-20.1,-43.9,-19.9]}))
            (root/'Data/raw/roads/cg_medians.geojson').write_text(json.dumps({'features':[]}))
            with patch('road_photo_model.ROOT',root),patch('road_photo_model.PhotoIndex') as photos:
                photos.return_value.match.return_value=None
                _,parts,_,_=from_records([road],{},SimpleNamespace(curbs=[],medians=[]))
            surface=parts[0]
            self.assertEqual(surface['surface'],'paved')
            self.assertTrue(surface['geometry'].covers(Point(x+10,y+5.5)))
            self.assertFalse(surface['geometry'].covers(Point(x+10,y)))
            self.assertAlmostEqual(surface['geometry'].symmetric_difference(polygon).area,0)
    def index(self,*lines):
        return CurbCorridorIndex(list(lines),[{'provider':'survey','source_id':i,'surface':'paved'} for i in range(len(lines))])
    def test_same_side_kerbs_recover_the_real_corridor(self):
        index=self.index(LineString([(-5,2),(35,2)]),LineString([(-5,9),(35,9)]))
        result=index.propose(LineString([(0,0),(30,0)]),6)
        self.assertIsNotNone(result);self.assertAlmostEqual(result['width_m'],7)
        self.assertAlmostEqual(result['offset_from_previous_m'],5.5)
        polygon=shape(result['polygon']);self.assertAlmostEqual(polygon.area,210)
        self.assertEqual(polygon.bounds,(0,2,30,9))
    def test_correctly_aligned_street_is_unchanged(self):
        index=self.index(LineString([(-5,-3),(35,-3)]),LineString([(-5,3),(35,3)]))
        self.assertIsNone(index.propose(LineString([(0,0),(30,0)]),6))
    def test_one_side_and_crossing_features_are_insufficient(self):
        path=LineString([(0,0),(30,0)])
        self.assertIsNone(self.index(LineString([(-5,3),(35,3)])).propose(path,6))
        self.assertIsNone(self.index(LineString([(-5,3),(35,3)]),LineString([(10,0),(10,20)])).propose(path,6))
    def test_reversing_osm_direction_keeps_the_same_polygon(self):
        index=self.index(LineString([(-5,2),(35,2)]),LineString([(-5,9),(35,9)]))
        first=index.propose(LineString([(0,0),(30,0)]),6);second=index.propose(LineString([(30,0),(0,0)]),6)
        self.assertAlmostEqual(shape(first['polygon']).symmetric_difference(shape(second['polygon'])).area,0)
        self.assertAlmostEqual(first['offset_from_previous_m'],-second['offset_from_previous_m'])
    def test_diverging_edges_and_narrow_sidewalks_are_rejected(self):
        path=LineString([(0,0),(30,0)])
        self.assertIsNone(self.index(LineString([(-5,2),(35,2)]),LineString([(-5,4),(35,4)])).propose(path,6))
        self.assertIsNone(self.index(LineString([(-5,2),(35,2)]),LineString([(-5,7),(35,15)])).propose(path,6))
    def test_parking_private_and_already_measured_roads_are_protected(self):
        road={'highway':'residential','attributes':{'car_access':True,'width_estimated':True,'bridge':'no','tunnel':'no'}}
        self.assertTrue(eligible(road,{}))
        road['highway']='service';self.assertFalse(eligible(road,{}))
        road['highway']='residential';road['attributes']['car_access']=False;self.assertFalse(eligible(road,{}))
        road['attributes']['car_access']=True;self.assertFalse(eligible(road,{'curb_measurement':{'width_m':6}}))
        road['attributes']['bridge']='yes';self.assertFalse(eligible(road,{}))
    def test_closed_block_complement_fills_street_between_kerbs(self):
        from shapely.geometry import box
        curbs=[LineString(box(-100,-100,100,2).exterior.coords),LineString(box(-100,9,100,100).exterior.coords)]
        blocks=ClosedCurbBlocks(curbs,[{'provider':'GeoContagem mapped curb','surface':'paved','source_id':i} for i in range(2)])
        path=LineString([(0,0),(30,0)]);result=blocks.propose(path,6)
        self.assertIsNotNone(result);polygon=shape(result['polygon'])
        self.assertAlmostEqual(polygon.bounds[1],2);self.assertAlmostEqual(polygon.bounds[3],9)
        for curb in curbs:self.assertEqual(polygon.intersection(__import__('shapely').geometry.Polygon(curb)).area,0)
        self.assertFalse(result['centerline_is_route'])
        self.assertIsNone(blocks.propose(LineString([(0,5.5),(30,5.5)]),6))
