"""Move only affected staged road files into a project-local backup before rebuilding."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Dependencies/python'))
from shapely.geometry import Point,box
from shapely.ops import transform
from road_model import PROJECT
from prepare_roads import STAGE,RAW,write

def stage():
    photos=json.loads((ROOT/'Data/references/road_photo_observations.json').read_text(encoding='utf-8'))['observations']
    areas=[Point(*PROJECT.transform(p['lon'],p['lat'])).buffer(85) for p in photos]
    manifest=json.loads((STAGE/'roads.json').read_bytes());backup=RAW/('pre_photo_tiles_'+time.strftime('%Y%m%d-%H%M%S'));backup.mkdir()
    assert backup.resolve().is_relative_to((ROOT/'Data/raw/roads').resolve())
    dirty=[]
    for tile in manifest['tiles']:
        y,x=map(int,tile['id'].split('_'));bounds=transform(PROJECT.transform,box(x*.005,y*.005,(x+1)*.005,(y+1)*.005))
        if not any(a.intersects(bounds) for a in areas):continue
        source=(STAGE/tile['file']).resolve();assert source.is_relative_to(STAGE.resolve())
        destination=(backup/source.name).resolve();assert destination.is_relative_to(backup.resolve())
        source.replace(destination);dirty.append(tile['id'])
    write(RAW/'photo_dirty_tiles.json',{'tiles':dirty,'backup':str(backup)})
    print('Preserved previous files and queued local photo updates for',len(dirty),'tiles; all other staged geometry will be reused.',flush=True)

if __name__=='__main__':stage()
