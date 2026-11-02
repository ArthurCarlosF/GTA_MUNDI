"""Diagnostic coverage map from actual OSM geometry; not a game screenshot."""
import sys,math,json,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
W,H=1440,1550;WEST,SOUTH,EAST,NORTH=-44.095,-20.045,-43.99,-19.93
if (ROOT/'Data/osm_provenance.json').exists():WEST,SOUTH,EAST,NORTH=json.loads((ROOT/'Data/osm_provenance.json').read_text(encoding='utf-8'))['bbox']
im=Image.new('RGB',(W,H),'#101923');d=ImageDraw.Draw(im)
fontpath='C:/Windows/Fonts/segoeui.ttf';boldpath='C:/Windows/Fonts/segoeuib.ttf'
font=ImageFont.truetype(fontpath,22);small=ImageFont.truetype(fontpath,17);large=ImageFont.truetype(boldpath,42);label=ImageFont.truetype(boldpath,24)
def xy(lat,lon):return (int(70+(lon-WEST)/(EAST-WEST)*(W-140)),int(170+(NORTH-lat)/(NORTH-SOUTH)*(H-330)))
tree=ET.parse(ROOT/'Data/raw/industrial_barreiro.osm');nodes={e.get('id'):(float(e.get('lat')),float(e.get('lon'))) for e in tree.findall('node')};landmarks=[]
for way in tree.findall('way'):
 t={e.get('k'):e.get('v') for e in way.findall('tag')};points=[nodes[e.get('ref')] for e in way.findall('nd') if e.get('ref') in nodes]
 if len(points)<2:continue
 pts=[xy(*p) for p in points]
 if 'highway' in t:
  kind=t['highway'];main=kind in ('motorway','trunk','primary','secondary')
  d.line(pts,fill='#74aaae' if main else '#344956',width=3 if main else 1)
 elif t.get('waterway'):d.line(pts,fill='#2e789d',width=2)
 elif t.get('building'):d.polygon(pts,fill='#253340')
 if t.get('shop')=='mall' and t.get('name'):landmarks.append((t['name'],sum(p[0] for p in points)/len(points),sum(p[1] for p in points)/len(points)))
for node in tree.findall('node'):
 t={e.get('k'):e.get('v') for e in node.findall('tag')}
 if t.get('place') and t.get('name') in ('Cidade Industrial','Lindeia','Tirol','Jatobá','Barreiro'):landmarks.append((t['name'],float(node.get('lat')),float(node.get('lon'))))
d.rectangle((0,0,W,140),fill='#101923');d.text((65,30),'GTA MUNDI',font=large,fill='#edf4f5');d.text((65,88),'Cobertura real coletada • Cidade Industrial / Barreiro',font=font,fill='#90a7b5')
offsets={'Cidade Industrial':(18,-35),'Itaú Power Shopping':(18,-15),'ViaShopping Barreiro':(18,15),'Tirol':(18,10),'Jatobá':(-120,15),'Lindeia':(-100,-35),'Barreiro':(15,-40)}
for name,lat,lon in landmarks:
 if name not in offsets:continue
 x,y=xy(lat,lon);dx,dy=offsets[name];d.ellipse((x-7,y-7,x+7,y+7),fill='#eab66a');bbox=d.textbbox((x+dx,y+dy),name,font=label);d.rectangle((bbox[0]-7,bbox[1]-5,bbox[2]+7,bbox[3]+5),fill='#101923');d.text((x+dx,y+dy),name,font=label,fill='#f2d2a1')
d.rectangle((60,1430,W-60,1515),fill='#172430');d.text((80,1445),'DIAGNÓSTICO DOS DADOS — não é imagem do jogo',font=font,fill='#edf4f5');d.text((80,1480),'© OpenStreetMap contributors • ODbL | contornos e ruas; fachadas não incluídas',font=small,fill='#90a7b5')
dest=ROOT/'Artifacts';dest.mkdir(exist_ok=True);im.save(dest/'coverage.png');print(dest/'coverage.png')
