"""Jointly fit estimated floors to mapped junctions, grades and clearances.

Laser observations are dated evidence, never hard deck engineering dimensions.
The linear program changes the least weighted height while keeping every
mapped shared node continuous. Its result is explicitly a simulation design.
"""
from collections import defaultdict
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix,hstack,eye,vstack
from shapely.geometry import Point

def fit_network(profiles,ways,nodes,incident,terrain):
    items=list(profiles.values());offset={};count=0
    for p in items:offset[p['id']]=count;count+=len(p['distance'])
    target=np.concatenate([p['height'] for p in items]);weights=np.ones(count)
    rows=[];cols=[];values=[];limits=[];eq_rows=[];eq_cols=[];eq_values=[];eq_limits=[];eq_types=[];context='junction'
    bounds=[(float(z-950),float(z-850)) for z in target];fixed={};junctions=defaultdict(list)
    def add(coeff,limit,equality=False):
        rr,cc,vv,ll=(eq_rows,eq_cols,eq_values,eq_limits) if equality else (rows,cols,values,limits)
        row=len(ll)
        for col,val in coeff.items():
            if abs(val)>1e-12:rr.append(row);cc.append(col);vv.append(val)
        ll.append(float(limit))
        if equality:eq_types.append(context)
    def expression(p,at):
        d=np.asarray(p['distance']);j=min(len(d)-2,max(0,int(np.searchsorted(d,at)-1)));t=float(np.clip((at-d[j])/(d[j+1]-d[j]),0,1));first=offset[p['id']]+j
        return {first:1-t,first+1:t}
    def merge(a,b):
        result=dict(a)
        for i,v in b.items():result[i]=result.get(i,0)-v
        return result
    for p in items:
        first=offset[p['id']];kind=p['kind'];car=p['record']['attributes']['car_access']
        grade=.65 if kind=='stairs' else (.12 if car else .2) if kind=='bridge' else (.15 if car else .25) if kind=='tunnel' else (.3 if car else .4)
        if p.get('deck_evidence'):weights[first:first+len(p['distance'])]=8
        for j,step in enumerate(np.diff(p['distance'])):
            add({first+j:-1,first+j+1:1},grade*step);add({first+j:1,first+j+1:-1},grade*step)
        if kind=='approach':
            for j in (0,len(p['distance'])-1):
                if abs(p['height'][j]-p['base'][j])<.05:fixed[first+j]=float(p['base'][j]-900)
        if kind=='tunnel' and p['record']['tags'].get('tunnel') not in ('building_passage','avalanche_protector'):
            for j,base in enumerate(p['base']):
                lo,hi=bounds[first+j];bounds[first+j]=(lo,min(hi,float(base-p['clearance_m']-.4-900)))
        w=ways[p['id']]
        for n in w['nodes']:
            at=p['line'].project(Point(nodes[n]));expr=expression(p,at);junctions[n].append(expr)
            if any(other not in profiles for other in incident[n]):
                ground=terrain.height(*nodes[n])
                if ground is not None:
                    context='ground_anchor';add(expr,ground-900,True);context='junction'
    for n,expressions in junctions.items():
        for other in expressions[1:]:add(merge(expressions[0],other),0,True)
    free_bounds=list(bounds)
    for i,z in fixed.items():bounds[i]=(z,z)
    crossings=set()
    for p in items:
        if p['kind'] not in ('bridge','stairs'):continue
        for c in p.get('crossings',[]):
            key=(c['upper'],c['lower'],*np.round(c['point'],3))
            if key in crossings or c['upper'] not in profiles:continue
            crossings.add(key);upper=profiles[c['upper']];point=Point(c['point'])
            a=expression(upper,upper['line'].project(point));clearance=c['clearance_estimated_m']+.5
            lower=profiles.get(c['lower'])
            if lower:
                b=expression(lower,lower['line'].project(point));coeff=merge(b,a);limit=-clearance
            else:
                ground=terrain.height(*c['point'])
                if ground is None:continue
                coeff={i:-v for i,v in a.items()};limit=-clearance-ground+900
            add(coeff,limit)
    # Absolute height deviations: z-t<=target and -z-t<=-target.
    constraints=coo_matrix((values,(rows,cols)),shape=(len(limits),count)).tocsr()
    zero=coo_matrix((len(limits),count)).tocsr();identity=eye(count,format='csr')
    matrix=vstack((hstack((constraints,zero)),hstack((identity,-identity)),hstack((-identity,-identity))),format='csr')
    rhs=np.r_[limits,target-900,900-target]
    equality=coo_matrix((eq_values,(eq_rows,eq_cols)),shape=(len(eq_limits),count)).tocsr()
    objective=np.r_[np.zeros(count),weights]
    print('Joint connection height design',count,'stations',len(limits),'inequalities',len(eq_limits),'junction constraints',flush=True)
    result=linprog(objective,A_ub=matrix,b_ub=rhs,A_eq=hstack((equality,coo_matrix((len(eq_limits),count)))),b_eq=eq_limits,
        bounds=bounds+[(0,None)]*count,method='highs',options={'time_limit':180})
    report={'success':bool(result.success),'status':result.message,'stations':count,'junction_constraints':len(eq_limits),'crossings':len(crossings),
        'scope':'Estimated simulation floor design. Weighted dated evidence, mapped junction equality, grade limits and crossing clearance; not surveyed engineering elevations.'}
    if not result.success:
        selected=np.asarray([kind=='junction' for kind in eq_types]);relaxed_equality=equality[selected];relaxed_limits=np.asarray(eq_limits)[selected]
        diagnostic=linprog(objective,A_ub=matrix,b_ub=rhs,A_eq=hstack((relaxed_equality,coo_matrix((int(selected.sum()),count)))),b_eq=relaxed_limits,
            bounds=free_bounds+[(0,None)]*count,method='highs',options={'time_limit':90})
        report['without_ground_anchors']={'success':bool(diagnostic.success),'status':diagnostic.message}
        if diagnostic.success:
            report['without_ground_anchors']['fixed_endpoint_drift']=[{'index':int(i),'metres':float(diagnostic.x[i]-z)} for i,z in fixed.items() if abs(diagnostic.x[i]-z)>.05]
        from scipy.sparse import save_npz
        from fetch_connection_sources import RAW,save
        save_npz(RAW/'height_inequalities.npz',matrix);save_npz(RAW/'height_equalities.npz',hstack((equality,coo_matrix((len(eq_limits),count))),format='csr'))
        save(RAW/'height_problem.json',{'objective':objective.tolist(),'rhs':rhs.tolist(),'equality_rhs':eq_limits,'equality_types':eq_types,
            'bounds':bounds+[(0,None)]*count,'free_bounds':free_bounds+[(0,None)]*count,'profiles':[{ 'id':p['id'],'first':offset[p['id']],'count':len(p['distance'])} for p in items]})
        return report
    height=result.x[:count]+900;changes=[]
    for p in items:
        first=offset[p['id']];h=height[first:first+len(p['distance'])];maximum=float(max(abs(h-p['height'])))
        if maximum>1e-5:
            changes.append({'id':p['id'],'maximum_correction_m':maximum})
            p['pre_joint_design_height']=np.asarray(p['height']).tolist();p['height']=h
            p['vertical_source']+='; jointly adjusted as an estimated design for mapped-node continuity, grades and real crossing clearance'
            p['joint_height_design_estimated']=True
    report.update(changes=changes,max_correction_m=max([c['maximum_correction_m'] for c in changes] or [0]),
        max_inequality_residual_m=float(max(matrix@result.x-rhs)),max_junction_error_m=float(max(abs(equality@result.x[:count]-eq_limits))) if eq_limits else 0)
    return report
