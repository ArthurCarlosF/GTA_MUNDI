"""Geographic cache/persistence prototype. Not yet wired to Unreal actor streaming."""
import json, math, os
from pathlib import Path
class WorldCache:
    def __init__(self,root):self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.loaded=set()
    def key(self,lat,lon):return (math.floor(lat/.002),math.floor(lon/.002))
    def path(self,key):return self.root/('%d_%d.json'%key)
    def save(self,key,changes):
        p=self.path(key);temp=p.with_suffix('.tmp');temp.write_text(json.dumps(changes,sort_keys=True),encoding='utf-8');os.replace(temp,p)
    def read(self,key):
        p=self.path(key);return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    def expand(self,lat,lon,radius_m):
        if not all(math.isfinite(v) for v in (lat,lon,radius_m)) or abs(lat)>85 or abs(lon)>179 or not 0<=radius_m<=10000:raise ValueError('Unsupported region/radius')
        dy=radius_m/110574;dx=radius_m/(111320*math.cos(math.radians(lat)))
        a=self.key(lat-dy,lon-dx);b=self.key(lat+dy,lon+dx)
        return {(y,x) for y in range(a[0],b[0]+1) for x in range(a[1],b[1]+1)}
    def update(self,wanted):
        added=wanted-self.loaded;removed=self.loaded-wanted;self.loaded=set(wanted);return added,removed
