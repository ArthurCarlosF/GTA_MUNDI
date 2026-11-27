"""Interpret available 2015 laser evidence conservatively alongside dated photos."""
import json,math
from functools import lru_cache
from collections import Counter,defaultdict
import numpy as np
from connection_mesh import basis
from connection_lidar import Lidar
from disk_guard import ROOT

class Evidence:
    def __init__(self):
        self.lidar=Lidar();self.styles=defaultdict(list);self.queries=[]
        p=ROOT/'Data/references/connection_photo_review.json'
        if p.exists():
            for observation in json.loads(p.read_bytes())['style_observations']:
                for identity in observation['candidate_way_ids']:self.styles[identity].append(observation)
    def style(self,identity):
        values=self.styles.get(identity.split('/')[0],[])
        if not values:return None
        family=Counter(v['style_family'] for v in values).most_common(1)[0][0]
        return {'family':family,'references':[v['photo_id'] for v in values if v['style_family']==family],
            'scope':'Dated appearance reference; colours/dimensions/hidden sides remain estimates'}
    @lru_cache(maxsize=40000)
    def ground(self,x,y):return self.lidar.ground(x,y)
    def deck(self,identity,line,width):
        if 'MDS' not in self.lidar.indices:return None
        style=self.style(identity);roof=bool(style and style['family']=='green_enclosed');samples=[]
        count=max(3,min(12,math.ceil(line.length/12)))
        for d in np.linspace(min(1,line.length*.1),max(line.length-1,line.length*.9),count):
            xy,n=basis(line,float(d));surface=self.lidar.surface(float(xy[0]),float(xy[1]),(n[1],-n[0]),width)
            if not surface:continue
            g=self.ground(float(xy[0]),float(xy[1]));height=surface['height_m']-(2.3 if roof else 0)
            samples.append({'distance_m':float(d),'xy':xy.tolist(),'height_m':height,'surface':surface,'ground':g,
                'roof_to_deck_estimated_m':2.3 if roof else 0})
        if len(samples)<3:return None
        # At least one actual elevated signal is required. A 2015 cloud of
        # bare road is not evidence of a bridge added in a later year.
        elevated=[s for s in samples if s['ground'] and s['height_m']-s['ground']['height_m']>2.2]
        if not elevated:return None
        d=np.asarray([s['distance_m'] for s in samples]);h=np.asarray([s['height_m'] for s in samples])
        fit=np.polyfit(d-d.mean(),h,1);residual=h-np.polyval(fit,d-d.mean());keep=abs(residual-np.median(residual))<max(.6,3*np.median(abs(residual-np.median(residual))))
        if keep.sum()<3 or np.ptp(d[keep])<min(8,line.length*.35):return None
        fit=np.polyfit(d[keep]-d[keep].mean(),h[keep],1);rms=float(np.sqrt(np.mean((h[keep]-np.polyval(fit,d[keep]-d[keep].mean()))**2)))
        if abs(fit[0])>.16 or rms>.65:return None
        result={'id':identity,'source':'PBH 2015 MDS surface echoes, constrained by MDT ground and dated appearance references',
            'samples':[s for i,s in enumerate(samples) if keep[i]],'slope':float(fit[0]),'mean_distance_m':float(d[keep].mean()),
            'intercept_m':float(fit[1]),'rms_m':rms,'year':2015,'estimated':True,
            'roof_correction_estimated':roof,'not_a_certified_engineering_survey':True}
        self.queries.append(result);return result
