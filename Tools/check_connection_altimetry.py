"""Compare available ground contours with DSM-derived source profiles.

Contours constrain soil, not a bridge deck or the inside of a covered passage.
This diagnostic deliberately does not mutate approved geography or infer an
engineering measurement from a 5 m contour interval.
"""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Dependencies/python'),str(ROOT/'Tools')]
import numpy as np,rasterio,shapely
from shapely.geometry import shape,Point
from shapely.strtree import STRtree
from connection_model import UNPROJECT
from fetch_connection_sources import RAW,save

def compare():
    features=json.loads((RAW/'local_contours_5m.geojson').read_bytes())['features']
    lines=np.array([shape(f['geometry']) for f in features],dtype=object);tree=STRtree(lines)
    profiles=json.loads((RAW/'profiles.json').read_bytes())['profiles'];records=[]
    with rasterio.open(ROOT/'Data/raw/dem/us_nga_egm08_25.tif') as geoid:
        for p in profiles:
            if p['kind']=='approach':continue
            for j in (0,len(p['xy'])//2,len(p['xy'])-1):
                x,y=p['xy'][j];point=Point(x,y);index=int(tree.nearest(point));distance=point.distance(lines[index])
                if distance>30:continue
                lon,lat=UNPROJECT.transform(x,y);n=float(next(geoid.sample([(lon,lat)]))[0])
                cota=float(features[index]['properties']['COTA']);estimate=cota+n
                records.append({'id':p['id'],'station':j,'lat':lat,'lon':lon,'contour_id':features[index]['properties']['ID_CN5M'],
                    'distance_m':round(distance,3),'cota_orthometric_like_m':cota,'approximate_geoid_N_m':n,
                    'approximate_ellipsoid_ground_m':estimate,'compiled_DSM_ground_m':p['base'][j],
                    'difference_m':estimate-p['base'][j],'not_a_deck_elevation':True})
    report={'source':'PBH 5 m contours (2015 ground mapping), resource 20221101; conversion with EGM2008 is approximate for the municipal vertical datum',
        'input_profiles_sha256':hashlib.sha256((RAW/'profiles.json').read_bytes()).hexdigest(),'samples':records,
        'large_discrepancies':[r for r in records if abs(r['difference_m'])>8 and r['distance_m']<15],
        'limitation':'One nearby 5 m contour is a ground check with several metres of uncertainty, not a measured deck, tunnel floor, riser or headroom. No profile was changed by this check.'}
    save(ROOT/'Artifacts/connection_altimetry_comparison.json',report)
    print('Contour ground checks',len(records),'large discrepancies',len(report['large_discrepancies']),flush=True)
    for r in report['large_discrepancies'][:15]:print(r,flush=True)
if __name__=='__main__':compare()
