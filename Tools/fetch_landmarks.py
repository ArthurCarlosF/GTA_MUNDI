import json,urllib.request,urllib.parse,sys
from pathlib import Path
from disk_guard import check,ROOT
query='''[out:json][timeout:60];nwr["name"~"Via.?Shopping|Ita[uú].*Power|Cidade Industrial|Lind[eé]ia|Barreiro|Tirol|Jatob[aá]",i](-20.08,-44.15,-19.87,-43.94);out center tags;'''
check(50*1024**2)
url='https://overpass.private.coffee/api/interpreter'
req=urllib.request.Request(url,data=urllib.parse.urlencode({'data':query}).encode(),headers={'User-Agent':'GTA-MUNDI-Development/0.1 (local geographic game prototype)'})
with urllib.request.urlopen(req,timeout=100) as r:data=r.read()
p=ROOT/'Data/raw/landmarks.json';p.write_bytes(data)
obj=json.loads(data)
if obj.get('remark'):raise RuntimeError(obj['remark'])
for e in obj['elements']:
 t=e.get('tags',{});p=e.get('center',e)
 print(e['type'],e['id'],t.get('name'),p.get('lat'),p.get('lon'),t.get('place',''),t.get('shop',''))
