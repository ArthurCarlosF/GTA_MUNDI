"""Render internal full-thumbnail checks for ambiguous contact-sheet observations."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'Data/raw/roads/extensions/sign_review';out.mkdir(exist_ok=True)
items=[]
for batch in (1,2):
    folder=out.parent/f'photo_review_sequences_{batch}'
    labels=json.loads((folder/'labels.json').read_bytes())
    review=json.loads((ROOT/f'Data/references/road_sequence_review_{batch}.json').read_text(encoding='utf-8-sig'))
    for i in sorted(set(review['signCandidates']+review['paintCandidates'])):
        p=labels[i-1];items.append((batch,i,p,folder/f"{p['photo_id']}.jpg"))
for offset in range(0,len(items),4):
    canvas=Image.new('RGB',(1920,1160),'white');draw=ImageDraw.Draw(canvas)
    for j,(batch,i,p,path) in enumerate(items[offset:offset+4]):
        x=(j%2)*960;y=(j//2)*580
        im=Image.open(path);im.thumbnail((960,540));canvas.paste(im,(x,y))
        draw.text((x+5,y+544),f"Batch {batch} | {i} | {p['photo_id']} | {p['name']}",fill='black')
    canvas.save(out/f'candidates_{offset//4+1:02}.png')
print(f'{len(items)} candidates, {(len(items)+3)//4} pages')
