"""Merge only visually reviewed reference batches; keep all exclusions auditable."""
import datetime,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REF=ROOT/'Data/references';RAW=ROOT/'Data/raw/roads/extensions'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def finalize():
    data=read(REF/'road_photo_observations.json')
    original=[p for p in data['observations'] if not p.get('sequence_review_batch')]
    observations=list(original);ids={p['photo_id'] for p in original};batches=[]
    for batch in (1,2):
        ledger_path=REF/f'road_sequence_review_{batch}.json';ledger=read(ledger_path)
        folder=RAW/f'photo_review_sequences_{batch}';labels=read(folder/'labels.json')
        assert ledger['reviewed']==len(labels) and ledger.get('candidatesReviewed'), 'Incomplete visual review'
        sets={key:set(ledger.get(key,[])) for key in ('asphalt','cobble','concrete','white','yellowDash','yellowDouble','yellowSingle','mixedWhite')}
        used=0;excluded=[]
        for p in labels:
            i=p['index'];key=str(i)
            if key in ledger['excluded']:
                excluded.append({'photo_id':p['photo_id'],'index':i,'reason':ledger['excluded'][key]});continue
            assert p['photo_id'] not in ids,'Reference batches must not duplicate one another'
            ids.add(p['photo_id']);used+=1
            row={k:v for k,v in p.items() if k not in ('user','review_surface')}
            row['sequence_review_batch']=batch
            row['surface']=next((s for s in ('asphalt','cobble','concrete') if i in sets[s]),'paved')
            row.update(white_dashed_visible=i in sets['white'],yellow_center_dashed_visible=i in sets['yellowDash'],
                yellow_center_double_visible=i in sets['yellowDouble'],yellow_center_single_visible=i in sets['yellowSingle'],mixed_white_lane_styles=i in sets['mixedWhite'])
            if key in ledger['speedSigns']:row['speed_sign_kmh']=ledger['speedSigns'][key]
            if key in ledger['categorizedSigns']:
                row['categorized_speed_sign_kmh']=ledger['categorizedSigns'][key]
                row['categorized_speed_scope']='Historical category-specific panel; retained as evidence, not assigned as one unrestricted speed or current whole-way limit.'
            if key in ledger.get('temporarySigns',{}):row['temporary_work_speed_sign_kmh']=ledger['temporarySigns'][key]
            if key in ledger.get('candidateDecisions',{}):row['candidate_decision']=ledger['candidateDecisions'][key]
            row['scope']='Dated local visual interpretation; same OSM way, segment midpoint <=35m from camera GPS and line <=25m. No whole-road inference or surveyed sign coordinates.'
            row['review_method']='Visual review of every selected reference in 12-photo contact sheets; ambiguous sign/paint candidates rechecked in four-photo full-thumbnail sheets. Uncertain material kept generic paved. False paint flags mean unconfirmed, not surveyed absence.'
            observations.append(row)
        batches.append({'batch':batch,'selected':len(labels),'visually_reviewed':ledger['reviewed'],'adopted':used,'excluded':excluded,
            'ledger':ledger_path.name,'ledger_sha256':hashlib.sha256(ledger_path.read_bytes()).hexdigest()})
    data['observations']=observations;save(REF/'road_photo_observations.json',data)
    audit=read(REF/'road_photo_review_audit.json');audit.setdefault('original_grid_reviewed',len(original))
    audit['reviewed']=len(observations)+sum(len(b['excluded']) for b in batches)
    audit['adopted_references']=len(observations);audit['sequence_batches']=batches
    audit['sequence_spatial_coverage_review_complete']=True;audit['reviewed_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    audit['scope']='Grid references plus spatial coverage selection from fully paginated discovered sequences. Not frame-by-frame visual inspection of all 7713 metadata records. Selection/exclusions in road_sequence_selection_1/2.json; thumbnails are internal references, not game textures.'
    audit['photo_speed_sign_points']=sum('speed_sign_kmh' in p for p in observations)
    audit['categorized_speed_panels']=sum('categorized_speed_sign_kmh' in p for p in observations)
    save(REF/'road_photo_review_audit.json',audit)
    print(json.dumps({'adopted':len(observations),'batches':batches,'speed_sign_points':audit['photo_speed_sign_points']},ensure_ascii=False))
if __name__=='__main__':finalize()
