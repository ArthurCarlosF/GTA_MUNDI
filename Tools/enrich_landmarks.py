"""Apply observed landmark details to the existing regional tile dataset.

The photo is reference only. Footprints and chimney positions are sourced from
OSM; individual facade dimensions and chimney diameters remain estimates.
"""
import hashlib, json, math, os, xml.etree.ElementTree as ET
from prepare_world import ROOT,Frame,STEP,N,key
from disk_guard import check

MALLS={'way:1319997162','relation:5706955:0','relation:5706955:1'}
CHIMNEYS={'5008618546','5008618547','5008618548','5008618549'}
PROFILE='viashopping-photo-2026-08-v1'

def save(path,value):
    data=json.dumps(value,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8');check(len(data)*2)
    temporary=path.with_suffix('.json.tmp');temporary.write_bytes(data);os.replace(temporary,path);return len(data)

def add_facade_bands(building):
    if building.get('fidelity_profile')==PROFILE:return False
    original=building['vertices'];indices=building['indices'];roof=[];walls=[];offset=0
    while offset<len(indices):
        i=indices[offset]
        if indices[offset:offset+6]==[i,i+2,i+1,i+1,i+2,i+3]:walls.append(original[i:i+4]);offset+=6
        else:roof.append([original[j] for j in indices[offset:offset+3]]);offset+=3
    if not walls:return False
    vertices=[];colors=[];triangles=[]
    def append(points,palette,order):
        start=len(vertices);vertices.extend(points);colors.extend([palette]*len(points));triangles.extend(start+i for i in order)
    for face in roof:append(face,[124,123,118],[0,1,2])
    # Ground-floor glass and alternating concrete bands visible in the photograph.
    bands=[(0,.19,[49,63,71]),(.19,.30,[132,129,125]),(.30,.44,[84,85,88]),(.44,.54,[135,131,126]),(.54,.68,[86,87,90]),(.68,.78,[138,134,129]),(.78,.93,[88,89,94]),(.93,1,[127,124,119])]
    def mix(a,b,t):return [x+(y-x)*t for x,y in zip(a,b)]
    for a,b,c,d in walls:
        for low,high,color in bands:append([mix(a,c,low),mix(b,d,low),mix(a,c,high),mix(b,d,high)],color,[0,2,1,1,2,3])
    building.update(vertices=vertices,indices=triangles,vertex_colors=colors,fidelity_profile=PROFILE)
    return True

def make_chimney(node,tile):
    tags={t.get('k'):t.get('v') for t in node.findall('tag')};lat=float(node.get('lat'));lon=float(node.get('lon'));height=float(tags['height'])
    if tags.get('man_made')!='chimney' or tags.get('material')!='brick':raise ValueError('Unexpected chimney tags; review sources')
    frame=Frame(*tile['anchor']);center=frame.local(lat,lon,tile['anchor'][2]);iy,ix=key(lat,lon)
    row=(lat/STEP-iy)*N;col=(lon/STEP-ix)*N;y=min(N-1,max(0,int(row)));x=min(N-1,max(0,int(col)));dy=row-y;dx=col-x
    grid=tile['sections'][0]['vertices'];q=y*(N+1)+x
    ground=(1-dy)*((1-dx)*grid[q][2]+dx*grid[q+1][2])+dy*((1-dx)*grid[q+N+1][2]+dx*grid[q+N+2][2])
    segments=20;vertices=[];indices=[];colors=[]
    rings=[(-.4,3.3,[116,82,63]),(3.5,3.23,[139,86,60]),(height*.48,2.62,[144,87,58]),(height-.8,1.9,[133,78,52]),(height,2.02,[106,70,53])]
    for z,radius,color in rings:
        for i in range(segments):
            angle=i*math.tau/segments;vertices.append([float(center[0]+radius*math.cos(angle)),float(center[1]+radius*math.sin(angle)),ground+z]);colors.append(color)
    for row_index in range(len(rings)-1):
        for i in range(segments):
            a=row_index*segments+i;b=row_index*segments+(i+1)%segments;c=a+segments;d=b+segments;indices.extend([a,c,b,b,c,d])
    center_index=len(vertices);vertices.append([float(center[0]),float(center[1]),ground+height]);colors.append([78,58,48]);top=(len(rings)-1)*segments
    for i in range(segments):indices.extend([center_index,top+(i+1)%segments,top+i])
    return {'id':'node:'+node.get('id'),'name':'Chaminé da Itaú','vertices':vertices,'indices':indices,'color':[138,85,61],'vertex_colors':colors,'height_estimated':False,'height_m':height,'diameter_estimated':True,'fidelity_profile':'itau-brick-chimney-v1','location_source':'OSM / Decreto 10186/99'}

def enrich():
    root=ROOT/'Data/generated';manifest_path=root/'world.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'));tiles={t['id']:t for t in manifest['tiles']}
    tree=ET.parse(ROOT/'Data/raw/industrial_barreiro.osm');nodes=[n for n in tree.findall('node') if n.get('id') in CHIMNEYS]
    if len(nodes)!=4:raise ValueError('Expected the four OSM heritage chimney positions')
    by_tile={}
    for node in nodes:
        iy,ix=key(float(node.get('lat')),float(node.get('lon')));by_tile.setdefault(f'{iy}_{ix}',[]).append(node)
    candidates=set(by_tile)|{'-3996_-8805','-3995_-8805'};changed=0;identified=set()
    for tile_id in sorted(candidates):
        if tile_id not in tiles:raise ValueError(f'Missing mapped landmark tile: {tile_id}')
        entry=tiles[tile_id];path=root/entry['file'];tile=json.loads(path.read_text(encoding='utf-8'));dirty=False
        for building in tile['buildings']:
            if building['id'] in MALLS:identified.add(building['id']);dirty=add_facade_bands(building) or dirty
        ids={b['id'] for b in tile['buildings']}
        for node in by_tile.get(tile_id,[]):
            if 'node:'+node.get('id') not in ids:tile['buildings'].append(make_chimney(node,tile));dirty=True
        if dirty:entry['bytes']=save(path,tile);changed+=1
        entry['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    if identified!=MALLS:raise ValueError(f'Missing source mall footprint: {MALLS-identified}')
    manifest['landmark_fidelity']={'via_shopping':sorted(identified),'chimneys':['node:'+identity for identity in sorted(CHIMNEYS)],'reference':'Data/references/survey.json','dimensions':'OSM footprints and chimney heights; facade bands and chimney diameters visually approximated'}
    save(manifest_path,manifest);print(f'{len(identified)} ViaShopping footprints styled, {len(nodes)} chimneys located, {changed} tiles updated.')

if __name__=='__main__':enrich()
