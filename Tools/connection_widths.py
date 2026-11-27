"""Conservative width bounds for adjacent mapped pedestrian ramp flights."""
import math
import numpy as np
from shapely.geometry import Point
from shapely.strtree import STRtree
from connection_mesh import basis

def constrain_parallel_flights(profiles):
    selected=[p for p in profiles if p['kind'] in ('bridge','stairs','approach') and not p['record']['attributes']['car_access']]
    lines=[p['line'] for p in selected];tree=STRtree(lines);changed=0
    for i,p in enumerate(selected):
        attrs=p['record']['attributes']
        if not attrs['width_estimated']:continue
        old=float(attrs['width_m']);bounds=[]
        for fraction in np.linspace(.1,.9,9):
            at=p['line'].length*float(fraction);xy,n=basis(p['line'],at);point=Point(xy);z=float(np.interp(at,p['distance'],p['height']))
            for j in tree.query(point,predicate='dwithin',distance=min(2.5,old)):
                if i==j:continue
                other=selected[j];w=other['record']['attributes'];along=other['line'].project(point)
                if along<.3 or along>other['line'].length-.3:continue
                q,m=basis(other['line'],along);separation=point.distance(other['line'])
                difference=abs(z-float(np.interp(along,other['distance'],other['height'])))
                if not .95<=separation<(old+w['width_m'])/2-.04 or abs(np.dot(n,m))<.95 or not .3<difference<2.5:continue
                limit=separation-.12 if w['width_estimated'] else 2*(separation-w['width_m']/2-.1)
                if .95<=limit<old:bounds.append({'other':other['id'],'station_m':at,'separation_m':separation,'height_difference_m':difference,'width_upper_bound_m':limit})
        if bounds:
            p['corridor_width_m']=min(b['width_upper_bound_m'] for b in bounds);p['width_constraints']=bounds
            p['width_source']='Estimated upper bound from close parallel mapped pedestrian flights; not a field measurement';changed+=1
    return changed
