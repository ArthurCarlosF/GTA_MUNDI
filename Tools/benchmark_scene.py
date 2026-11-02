"""CPU/input benchmark only; does not claim Unreal FPS or GPU memory."""
import json,math,time,tracemalloc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];base=ROOT/'Data/generated'
world=json.loads((base/'world.json').read_text(encoding='utf-8'))
selected=[t for t in world['tiles'] if math.hypot(*t['center'][:2])<1550]
start=time.perf_counter();tracemalloc.start();scene=[];size=vertices=triangles=buildings=0
for tile in selected:
    path=base/tile['file'];size+=path.stat().st_size;data=json.loads(path.read_text());scene.append(data);buildings+=len(data['buildings'])
    for section in data['sections']+data['buildings']:vertices+=len(section['vertices']);triangles+=len(section['indices'])//3
current,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
report={'scope':'Python JSON input loading for initial streaming envelope; NOT Unreal frame time or GPU memory','tiles':len(selected),'buildings':buildings,'vertices':vertices,'triangles':triangles,'json_bytes':size,'read_parse_seconds':time.perf_counter()-start,'python_traced_peak_bytes':peak,'world_tiles':len(world['tiles']),'world_buildings':world['stats']['buildings']}
out=ROOT/'Artifacts/scene_input_benchmark.json';out.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
