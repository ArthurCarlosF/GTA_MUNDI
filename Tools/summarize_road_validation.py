"""Record final runtime evidence and close only the road checklist after review."""
import argparse,datetime,hashlib,json,shutil
from pathlib import Path
from disk_guard import ROOT,check
REF=ROOT/'Data/references';ART=ROOT/'Artifacts';GENERATED=ROOT/'Data/generated'
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def relative(path):return path.relative_to(ROOT).as_posix()
def latest(pattern):
    paths=sorted(ROOT.glob(pattern));assert paths,pattern
    return paths[-1]
def text(path):
    payload=path.read_bytes()
    return payload.decode('utf-16' if payload.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
def summarize(visual_reviewed=False):
    assert visual_reviewed,'Review final road/gameplay/minimap captures before closing this item'
    check();geometry=read(ART/'road_validation.json');overlay=read(GENERATED/'roads.json')
    inventory=read(REF/'road_source_inventory.json');photo=read(REF/'road_photo_review_audit.json')
    assert inventory['automatic_source_review_complete']
    assert geometry['checks']['tiles']==504 and geometry['road_records']==13167
    assert geometry['checks']['vertices']==overlay['vertices']
    assert 'Ran 17 tests' in text(ART/'roads_sequence_units.log') and 'OK' in text(ART/'roads_sequence_units.log')
    alignment=None
    if (ART/'road_curb_alignment_validation.json').exists():
        alignment=read(ART/'road_curb_alignment_validation.json')
        assert 'Ran 8 tests' in text(ART/'road_curb_alignment_units.log') and 'OK' in text(ART/'road_curb_alignment_units.log')
    # Every final runtime report must postdate this installed overlay.
    installed=(GENERATED/'road_rules.json').stat().st_mtime
    checks={}
    for key,pattern,name in (
        ('packaged_road_render','Saved/RoadTests/*/Report/index.json','RoadSmoke'),
        ('packaged_playable','Saved/PackagedTests/*/Report/index.json','PlayableSmoke'),
        ('packaged_minimap','Saved/MinimapTests/*/Report/index.json','MinimapSmoke'),
        ('world_persistence','Saved/WorldTests/*/Report/index.json','WorldSmoke')):
        path=latest(pattern);assert path.stat().st_mtime>=installed, f'Stale {key}'
        report=read(path);test=next(t for t in report['tests'] if t['fullTestPath']=='GTA_MUNDI.'+name)
        assert test['state']=='Success',key
        checks[key]={'state':'Success','seconds':test['duration'],'report':relative(path),'platform':report['devices'][0]['platform']}
    assert checks['packaged_road_render']['platform']=='Windows'
    network=read(ART/'network_validation_packaged.json');assert set(network['server_and_clients'].values())=={'Success'}
    assert (ART/'network_validation_packaged.json').stat().st_mtime>=installed
    capture=latest('Saved/CharacterVisualTests/*/Gameplay/Saved/Screenshots/Windows/*.png')
    benchmark_path=latest('Saved/VisualTests/*/Saved/Diagnostics/runtime_benchmark.json');benchmark=read(benchmark_path)
    assert capture.stat().st_mtime>=installed and benchmark_path.stat().st_mtime>=installed
    assert benchmark['sample_count']>=100 and benchmark['average_fps']>0
    baseline=read(ART/'road_baseline_preservation.json');world=read(GENERATED/'world.json')
    for tile in world['tiles']:
        assert hashlib.sha256((GENERATED/tile['file']).read_bytes()).hexdigest()==baseline['base_tile_sha256'][tile['id']]
    spawn=read(ROOT/'Config/start_location.json');assert spawn==baseline['exact_requested_start']
    baseline['rechecked_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();save(ART/'road_baseline_preservation.json',baseline)
    report={'validated_utc':baseline['rechecked_utc'],'checks':checks,'network':network,'capture':relative(capture),
        'all_504_tiles_geometry_audited':True,'all_streets_visually_surveyed':False,'fidelity_complete':False,
        'automatic_source_work_completed':True,'source_inventory':'Data/references/road_source_inventory.json',
        'unit_tests':25 if alignment else 17,'curb_alignment_validation':alignment,'photo_references':photo['adopted_references'],'benchmark':{**benchmark,'report':relative(benchmark_path),
            'limitations':'Stationary initial scene, DirectX11, RX550, 1280x720, internal resolution75%, shadows/post-processing0. Not a traversal or maximum-quality benchmark.'},
        'note':'Roads item only. Nine rendered categories, reported alignment positions and normal gameplay visually reviewed; network on this PC (loopback), external LAN/internet not validated. Terrain/building bytes and exact spawn preserved.',
        'prior_failed_attempts':['Artifacts/road_playable_smoke.log','Artifacts/road_playable_retry.log'],
        'unsupported_test_invocation':'Earlier -Packaged -WorldOnly rejected by wrapper before running; corrected editor WorldOnly passed. No rejected invocation counted as a successful game test.'}
    save(ART/'road_runtime_validation.json',report);shutil.copy2(capture,ART/'ruas_gameplay.png')
    stats=overlay['stats'];unknown=stats['surface_missing_m']/1000
    final=f'''RUAS E ORGANIZAÇÃO VIÁRIA — conclusão em 21/11/2026

Item concluído pelo critério de fontes automáticas definido pelo usuário. O X vale para esta tarefa de ruas; não declara a cidade uma réplica exata nem conclui pontes, sinalização completa, trânsito NPC, ônibus ou o jogo inteiro.

O que foi entregue
- Camada atualizada nas 504 áreas do mapa, com {stats['roads']:,} registros e {stats['road_length_m']/1000:.2f} km de linhas analisadas, incluindo caminhos.
- Materiais por categoria de pavimento; larguras e deslocamentos locais derivados das bordas; meios-fios mapeados, canteiros e calçadas OSM. Nome da via, sentido, faixas e velocidade disponível aparecem no painel.
- {stats['mapped_curb_geometries']} geometrias de meios-fios e {stats['municipal_median_polygons']} canteiros. {stats['curb_profile_derived_m']/1000:.2f} km de perfis derivados de meios-fios e {stats['nonkerb_edge_profile_m']/1000:.2f} km adicionais derivados de outras bordas, todos estimados.
- {photo['adopted_references']} referências fotográficas locais aproveitadas; {stats['photo_referenced_parts']} associações com trechos, {stats['photo_surface_upgraded_parts']} melhorias locais de superfície e {stats['photo_paint_parts']} trechos com pintura apoiada por referência. Pinturas branca/amarela têm dimensões e posicionamento representativos.
- 57 pontos de fiscalização PBH e {photo['photo_speed_sign_points']} referências históricas de placas, próximas ao GPS da câmera. Não definem o limite atual de uma rua inteira; painéis por categoria/obras foram separados.

Pesquisa e aproveitamento
OSM de 20/11/2026, cadastros PBH e GeoContagem, fotografias aéreas municipais e KartaView cruzados. A consulta de fotos incluiu 460 buscas sem erro e todas as páginas de 22 sequências descobertas: 7.713 registros locais. Todas as 1.259 referências adicionais selecionadas por cobertura espacial foram visualmente revisadas; duas descartadas. Não houve inspeção visual individual dos 7.713 quadros, nem levantamento de todas as ruas reais.
Fontes auxiliares PBH, DNIT, Panoramax, Transcon, IBGE e DER foram examinadas. Escala inadequada, falta de localização confiável, cobertura vazia e limites de acesso foram registrados individualmente. Google/Mapillary não têm credenciais de serviço configuradas. Nenhuma falha temporária foi usada como prova de ausência de dados. Não foram copiadas imagens ou malhas privadas do Google.
O inventário Data/references/road_source_inventory.json delimita a pesquisa feita sob o acesso atual; não afirma esgotar toda informação existente na internet ou futuras atualizações.

Validação
- Geometria completa: {geometry['checks']['vertices']:,} vértices, {geometry['checks']['triangles']:,} triângulos, {geometry['checks']['sections']} seções. Índices, alturas, orientação e hashes aprovados.
- {report['unit_tests']} testes de processamento das ruas aprovados; executável aprovado em RoadSmoke (nove categorias), PlayableSmoke e MinimapSmoke. WorldSmoke aprovado no Editor; servidor e dois clientes aprovados no pacote, neste PC.
- Capturas reais de ruas, câmera normal e minimapa inspecionadas. Cena inicial parada: {benchmark['average_fps']:.2f} FPS médios, p95 {benchmark['p95_frame_ms']:.2f} ms, {benchmark['process_physical_memory_mib']:.0f} MiB RAM. Medição no perfil leve descrito em Artifacts/road_runtime_validation.json; não representa travessia de toda a região ou qualidade máxima.
- Os 504 arquivos de terreno/edificações e o ponto inicial exato foram preservados. Nenhum arquivo de outro projeto removido.

Aproximações e dados que permitirão avançar depois
- Restam {unknown:.2f} km sem classificação de superfície ({unknown/(stats['road_length_m']/1000)*100:.1f}% das linhas), além de pavimentos genéricos sem composição confirmada.
- Faltam faixas em {stats['missing_lanes']} registros, velocidade numérica em {stats['missing_maxspeed_kmh']} e confirmação OSM de pintura em {stats['missing_paint_confirmation']}. Contagens incluem caminhos; não equivalem somente a ruas para carros.
- Larguras derivadas, sentidos sem indicação explícita, textura/desgaste, largura/altura de calçadas e posicionamento da pintura continuam estimados. Relevo de 30 m não é levantamento da seção vertical da pista.
- Para melhorar além das fontes identificadas: levantamentos atuais georreferenciados de largura/faixas/pavimento/perfil vertical; fotos autorizadas das ruas sem cobertura; inventário preciso de velocidades/sentidos/sinalização; acesso autorizado a bases restritas, se o usuário optar por fornecê-lo.
- LAN de outro dispositivo e internet externa continuam pendentes de configuração/ensaio; o teste local não comprova esse alcance.

Abrir o jogo: D:\\Projetos\\GTA_MUNDI\\INICIAR_JOGO.cmd
Evidências: Artifacts/road_runtime_validation.json, road_validation.json e road_fidelity_report.json; TEST_RESULTS.md; Data/references/road_source_inventory.json.
'''
    (ROOT/'RELATORIO_RUAS.txt').write_text(final,encoding='utf-8')
    plan_path=ROOT/'PLANO_EMBELEZAMENTO.txt';plan=plan_path.read_text(encoding='utf-8-sig')
    marker='[ ] Com o OpenStreetMap utilizar "Tipo de pavimento, faixas, mão única e velocidade"'
    if marker in plan:
        assert plan.count('[X]')==1 and plan.count('[ ]')==7,'Unexpected checklist edits'
        plan=plan.replace(marker,marker.replace('[ ]','[X]'),1)
        start=plan.index('    Andamento em 19/11/2026:');end=plan.index('\n\n[ ]',start)
        plan=plan[:start]+'    Concluído em 21/11/2026 pelo critério geral: pesquisa das fontes identificadas e automaticamente aproveitáveis, melhorias aplicadas nas 504 áreas e validação real do executável. Referências, cobertura, estimativas e dependências restantes em RELATORIO_RUAS.txt, TEST_RESULTS.md e Data/references/road_source_inventory.json. O X não declara fidelidade integral; demais tarefas permanecem desmarcadas.'+plan[end:]
    assert plan.count('[X]')==2 and plan.count('[ ]')==6
    plan_path.write_text(plan,encoding='utf-8')
    print('Recorded final evidence, preserved 504 base files, and marked only the roads item X.')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--visual-reviewed',action='store_true');args=parser.parse_args();summarize(args.visual_reviewed)
