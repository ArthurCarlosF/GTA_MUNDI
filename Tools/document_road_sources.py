"""Publish the bounded road-source audit and the exact inputs of the installed overlay."""
import datetime,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'Data/raw/roads'

def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def document():
    previous=read(RAW/'manifest.json');extensions=read(RAW/'extensions/manifest.json');alternatives=read(RAW/'extensions/alternative_manifest.json')
    audit=read(RAW/'extensions/kartaview_coverage/audit.json');photos=read(ROOT/'Data/references/road_photo_observations.json')
    sequences=read(ROOT/'Data/references/road_sequence_audit.json');review=read(ROOT/'Data/references/road_photo_review_audit.json')
    complete=bool(sequences['all_pagination_complete'] and review.get('sequence_spatial_coverage_review_complete') and
        len(review.get('sequence_batches',[]))==2 and all(b['selected']==b['visually_reviewed'] for b in review['sequence_batches']) and
        review['adopted_references']==len(photos['observations']))
    sources=[s for s in previous['sources'] if s['key']!='pbh_pavement']
    for s in sources:
        if s['key'].startswith('pbh'):s['license']='Creative Commons Attribution (municipal catalogue)'
    sources+=extensions['sources']+alternatives['sources']
    entries=[]
    def entry(name,urls,disposition,evidence,reason):
        entries.append(dict(name=name,urls=urls,disposition=disposition,evidence=evidence,interpretation=reason))
    entry('OpenStreetMap current road ways',['https://overpass-api.de/api/interpreter'],'adopted','42ad442452a55434d64d7c98cb7cd03fc595b2f9e2f8259ff3b113231ca710ba; 13225 raw ways, timestamp 2026-11-20T12:42:43Z',
        '13167 eligible records. Geometry, named roads, explicit surface/width/lanes/oneway/speed/access. Original building data are preserved. Missing attributes remain identified.')
    entry('GeoContagem public road services',['https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/'],'adopted',
        'catalogue_audit/catalogues.json and summary.json; public root/SIGM_BD_Publico/Hosted inventories; pavement 5321, road edges 3385, medians 295',
        'Only explicit existing kerbs render as kerbs. Opposite road edges can constrain estimated width/centre offset; pavement class alone does not prove asphalt. Service aliases/duplicate MapServer and FeatureServer are not independent surveys.')
    entry('PBH official CKAN catalogue',['https://dados.pbh.gov.br/api/3/action/package_search'],'adopted',
        'catalogue_audit/catalogues.json, additional_searches.json and extensions/manifest.json; current CSV files plus dictionaries, MD5/SHA256 retained',
        'Active pavement 20261001 supersedes deprecated 20260803. Circulation/kerbs 20261103, medians/highway outlines 20261001. Two opposed flows on same carriageway corroborate estimated two-way circulation; absence of reverse flow never proves one-way. Right-of-way width is not carriageway width.')
    entry('PBH electronic enforcement',['https://dados.pbh.gov.br/api/3/action/package_show?id=fiscalizacao-eletronica'],'adopted',
        'extensions/fiscalizacao-eletronica.csv; 57 observations in the region, export 20261103',
        'Coordinate and speed are local point observations shown within 20m; never extrapolated to an entire road or used to invent a statutory limit.')
    entry('KartaView public street photographs',['https://api.kartaview.org/2.0/photo/','https://kartaview.org/terms'],'adopted',
        f"460 grid queries, {audit['errors']} errors; positive control Times Square; 254 unique geographic results/212 inside bbox. All pages of {len(sequences['sequences'])} discovered sequences fetched: {sequences['local_unique_frames']} local unique metadata records. 1259 spatially selected additional references visually reviewed, two excluded; {len(photos['observations'])} total usable references with current OSM way IDs. Full selection/review ledgers and hashes retained.",
        f"Dated local interpretations, including 2019/2020/2021. Same OSM way, <=35m camera-GPS to short segment midpoint and <=25m line distance, never whole-street inference. Explicit OSM and newer measured pavement retained. Paint placement/dimensions remain representative; mixed-style sections are not converted to an all-dashed template. {review['photo_speed_sign_points']} historical photographed speed point references; category-specific/temporary panels retained separately, not assigned as one general current speed. All metadata pages examined and spatial coverage references reviewed, not all 7713 frames visually inspected. No photographs in game assets. Attribution: © Grab and KartaView Contributors, CC BY-SA 4.0.")
    entry('Municipal georeferenced aerial photographs',['https://geoprocessamento.contagem.mg.gov.br/arcgis/rest/services/Hosted/Imagem_2023/MapServer','https://geoservicos.pbh.gov.br/ortofoto/ORTOFOTO/wms'],'adopted_as_context',
        'Data/references/aerial_sources.json; actual minimap tested in game',
        'Contagem 2023/PBH 2015 imagery helps spatial context. It is not a current metric survey of lane boundaries, speeds or curb cross-sections. Streaming cache only; no massive imagery redistribution.')
    entry('PBH planning/traffic auxiliary datasets',['https://dados.pbh.gov.br/api/3/action/package_show?id=classificacao-de-calcadas-lei-11181','https://dados.pbh.gov.br/api/3/action/package_show?id=velocidade-nos-corredores','https://dados.pbh.gov.br/api/3/action/package_show?id=quadra-viaria'],'excluded_fields',
        'All downloaded with dictionaries; extensions/manifest.json',
        'Sidewalk classification is planning treatment, not existing width. 2019 GPS corridor speed is observed travel speed, not legal limit. Block outline includes sidewalk and cannot identify actual carriageway boundaries. Espaco operacional is restaurant occupation, not street topology. Circulation node points do not resolve ambiguous legal directions beyond segment graphs.')
    entry('DNIT PNCV and pavement conservation',['https://www.gov.br/dnit/pt-br/acesso-a-informacao/dados-abertos/conjuntos-de-dados'],'no_additional_local_observations',
        'extensions/alternative_manifest.json; dnit_local_coverage.json; PNCV July2026 and conservation October2026 downloaded',
        'No speed points in the bbox; no conservation records for the local BR381 km475-495 corridor. Conservation ratings and linear kilometre records without precise matching are not road material or current street geometry.')
    entry('Panoramax public search',['https://api.panoramax.xyz/api/search?bbox=-44.095,-20.045,-43.99,-19.93&limit=1'],'empty_coverage',
        'extensions/panoramax.json: features=[], links=[]; valid response',
        'No indexed photographs returned in this region; no transient request failure used as evidence of exhaustion.')
    entry('Google Street View and Mapillary',['https://developers.google.com/maps/documentation/streetview/overview','https://help.mapillary.com/hc/en-us/articles/360010234680-Accessing-imagery-and-data-through-the-Mapillary-API'],'requires_user_access',
        'Official API documentation consulted; no configured API keys/tokens or paid access',
        'Not automatically available under the present access. User-supplied authorized imagery/surveys or separately configured service access can support later fidelity updates. No private Google 3D meshes/textures copied.')
    entry('Transcon radar descriptions',['https://www.transcon.contagem.mg.gov.br/portal/paginas-dinamicas-categoria/10/mapa-dos-radares'],'unlocated_point_descriptions',
        '52 address/speed descriptions; inspected example Av. Babita Camargos 1680; extensions/transcon_radar_example.html',
        'No precise coordinate inventory found in inspected public pages. Address points are not legal limits for entire ways. Radar/sign models belong to later signalling item; precise user data could resolve locations.')
    entry('IBGE BC250 2025',['https://geoftp.ibge.gov.br/cartas_e_mapas/bases_cartograficas_continuas/bc250/versao2025/informacoes_tecnicas/documentacao_tecnica__bc250_2025_12_04.pdf'],'insufficient_scale',
        'Official technical documentation consulted, pp.5-7; scale 1:250000, generalized features; warns against enlarged use',
        'Does not supply existing urban lane/kerb dimensions or paint plans. Coarser national road geometry would degrade detailed municipal/OSM alignments; not substituted for these sources.')
    entry('DER-MG road network and physical condition reports',['https://der.mg.gov.br/transportes/rodovias/16-transportes/738-malha-do-estado','https://der.mg.gov.br/transportes/rodovias/16-transportes'],'catalogue_review_only',
        'Official indexed catalogue describes state network July2025 summary and condition reports (2020/2019); direct page returned403, also retried through browser fetch and alternative host; extensions/der_inventory.html',
        'No accessible detailed local urban lane/paint/kerb survey discovered. Road condition summaries are not measurements of these fields. 403 is recorded as an access limitation, not proof that the underlying agency has no more data.')
    inventory={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'bbox':previous['bbox'],
        'scope':'Current road pavement, cross-section estimates, lane/direction/speed attributes, mapped kerbs/sidewalks and dated local paint. Bridges/tunnels/signalling/NPC traffic are separate checklist items.',
        'automatic_source_review_complete':complete,'meaning':'Bounded audit of identified pertinent public catalogues and imagery under current access, not a claim that all information on the internet or future updates has been exhausted.',
        'full_real_world_fidelity':False,'entries':entries,
        'user_dependent_remainder':['Current georeferenced road surveys with widths/lane boundaries/materials','Dated authorized photographs covering missing streets and intersections','Exact local statutory speed/direction/sign inventories for missing attributes','Surveyed vertical road/kerb/sidewalk profiles; terrain is existing 30m DSM','Service credentials or restricted datasets if the user chooses to provide them']}
    save(ROOT/'Data/references/road_source_inventory.json',inventory)
    provenance={'bbox':previous['bbox'],'accessed_utc':inventory['accessed_utc'],'sources':sources,
        'superseded_inputs':[s for s in previous['sources'] if s['key']=='pbh_pavement'],
        'source_inventory':'road_source_inventory.json','photographic_observations':'road_photo_observations.json',
        'sequence_pagination_audit':'road_sequence_audit.json','photographic_review_audit':'road_photo_review_audit.json',
        'notes':['Explicit OSM pavement retained on conflict. All inferred widths/directions remain estimates.',
            'Misplaced/incomplete public paving can use stable mapped kerb pairs or closed GeoContagem block boundaries. All service/parking roads and accepted local profiles are preserved; rejected/accepted proposals and source IDs are recorded in Artifacts/road_curb_alignment.json. These polygons are not a validated NPC routing graph.',
            'Current PBH pavement uses active dataset trecho-com-pavimentacao-3, export20261001; row observation dates are retained.',
            'Source review completion is distinct from full fidelity and from runtime validation. See checklist and runtime report.',
            'Representative materials and photographed paint dimensions are simulation, not scans or certified measurements.']}
    save(ROOT/'Data/references/roads_sources.json',provenance)
    # Update provenance only; geometry/anchors/hashes and the player start stay byte-identical.
    for path in (RAW/'overlay/roads.json',ROOT/'Data/generated/roads.json',ROOT/'Artifacts/road_fidelity_report.json'):
        report=read(path);report['sources']=provenance;report['source_inventory']='Data/references/road_source_inventory.json';save(path,report)
    print('Published current road inputs and bounded source inventory; fidelity_complete remains false.')

if __name__=='__main__':document()
