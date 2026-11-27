# GTA MUNDI — Cidade Industrial / Barreiro

Projeto Unreal Engine 5.5.4 em C++, com base planetária e dados reais de Contagem/Belo Horizonte.
**Consulte PROGRESS.md e TEST_RESULTS.md para saber exatamente o que foi executado. Código escrito não equivale a build jogável validado.**

Para jogar neste PC, abra `INICIAR_JOGO.cmd`. A distribuição testada está em `Build/Windows`. Para hospedar uma sessão, abra `INICIAR_SERVIDOR.cmd` e siga `NETWORK.md`.

Item de ruas concluído em 21/11/2026 pelo critério de fontes automáticas do plano: melhorias aplicadas nas 504 áreas e executável validado, com estimativas e lacunas registradas em `RELATORIO_RUAS.txt`. Isso não conclui os demais itens nem declara réplica integral da cidade. A sessão de servidor/dois clientes foi testada neste PC; LAN externa e internet ainda requerem configuração e ensaio.

Correção de alinhamento: alguns traçados OSM estavam fora dos limites municipais, deixando o pavimento deslocado apesar dos meios-fios corretos. `Tools/align_road_curbs.py` prepara uma proposta e `--apply` preserva cópias antes de aplicá-la; depois é necessário gerar, auditar, instalar e validar. O procedimento preserva vias de serviço/estacionamento, perfis locais aceitos e largura explícita. Usa pares estáveis de bordas ou contornos municipais fechados para preencher a pista em cruzamentos; propostas que invadem prédios/canteiros são rejeitadas. Auditoria em `Artifacts/road_curb_alignment.json` e preservação/pontos das capturas em `Artifacts/road_curb_alignment_validation.json`. A correção já aplicada deve ser retomada com `prepare_roads.py --from-rules --resume`, sem aplicar novamente o mesmo lote.

Os contornos corrigidos ficam em `road_rules.json`, no campo `curb_alignment.polygon` de cada trecho. Servem de limites para a futura circulação; não são um grafo de trajetos NPC validado. Quando `centerline_is_route=false`, a linha é apenas referência de proximidade do HUD e não pode ser usada como caminho de veículo. Manter o traçado OSM original como topologia de referência não significa autorizar carros a segui-lo através de uma quadra.

## Preparar e abrir
Engine escolhida: `D:\UE_5.5`. MSVC 14.38 recuperado isoladamente em Dependencies/MSVC, com hashes verificados contra o catálogo Microsoft. Windows SDK 10.0.22621 disponível.

Na pasta do projeto:
1. `powershell -ExecutionPolicy Bypass -File Tools/setup_unreal.ps1`
2. `powershell -ExecutionPolicy Bypass -File Tools/smoke_test.ps1`
3. Abrir `INICIAR_JOGO.cmd` ou o `.uproject` e executar Play.
4. Empacotar: `powershell -ExecutionPolicy Bypass -File Tools/package.ps1`.

setup_unreal compila, cria material de cores por vértice e salva o mapa Bootstrap. O script de smoke testa movimento, salto, posse do carro, aceleração e desembarque; seu relatório precisa ser lido antes de declarar sucesso.

`Tools/smoke_test.ps1 -WorldOnly` usa um diretório de teste separado para verificar a remoção de uma construção, a troca de tiles em uma viagem até o Jatobá e a recuperação da alteração ao reabrir o mapa.

## Controles

O minimapa no canto inferior direito acompanha o personagem e o carro usando fotografias aéreas reais. Norte fica para cima; a seta azul indica sua posição e direção. A largura mostrada corresponde a 500 m, com escala de 100 m. A imagem precisa de internet e dos serviços municipais disponíveis. Contagem usa fotos de 2023 e Belo Horizonte de 2015; mudanças posteriores às fotos podem diferir do Google Maps. Fora da cobertura ou sem conexão, o painel informa que a imagem está indisponível. `Tools/minimap_check.ps1 -Packaged` verifica carregamento real, caminhada, troca para o carro e mudança de bairro, com capturas do executável.

WASD: andar/dirigir. Mouse: câmera. Shift: correr. Espaço: pular/frear. E: entrar/sair do carro. R: recuperar personagem/carro. F: remover construção apontada, alteração persistida.
Console: `ExpandWorld 10000`, `Visit Tirol`, `Visit Lindeia`, `SaveWorld`. Visit é ferramenta de desenvolvimento e pode posicionar o jogador sobre um marco; não é navegação final.
Para adicionar fonte geográfica além do pacote atual: `powershell -ExecutionPolicy Bypass -File Tools/expand_world.ps1 -RadiusMeters 12000`. A ferramenta preserva a cobertura anterior e os IDs, baixa apenas via cache limitado e recompila as regiões offline. Reinicie o jogo após atualizar o pacote. A ferramenta inicial limita esse fluxo a 12 km; áreas maiores exigem extratos regionais apropriados.

## Dados reais

As ruas têm uma camada própria em todas as 504 áreas, cruzando OSM atualizado em 20/11/2026 com cadastros de Contagem/PBH. Materiais diferenciam asfalto, concreto, terra e outras categorias; pavimento desconhecido permanece neutro. Perfis locais derivados de bordas/meios-fios, calçadas mapeadas e recortes de canteiros melhoram a geometria. Meios-fios usam bandas planas representativas, sem altura medida. Pintura branca/amarela aparece somente perto das fotografias que a comprovam; suas dimensões e posições são simuladas. O painel superior informa via próxima, sentido (com indicação das estimativas), faixas e velocidade disponíveis. Fiscalização próxima é observação pontual, sem definir limite para toda a via.

A pesquisa automática e suas exclusões estão em `Data/references/road_source_inventory.json`, os dados usados em `roads_sources.json`, as observações locais em `road_photo_observations.json` e as lacunas em `Artifacts/road_fidelity_report.json`. O X do checklist segue o critério de fontes acessíveis definido pelo usuário; não significa réplica exata. Pontes/túneis, sinalização e circulação autônoma permanecem itens separados.

Para reproduzir a coleta, usar `Tools/fetch_road_sources.py`, `survey_road_catalogs.py`, `fetch_road_extensions.py`, `fetch_road_alternatives.py` e `audit_open_street_photos.py`. Referências fotográficas exigem revisão visual documentada antes de entrar em `road_photo_observations.json`. Gerar por `prepare_roads.py`, auditar por `validate_roads.py`, instalar por `prepare_roads.py --install-only` e criar amostras por `prepare_road_qa.py`. O fluxo preserva prédios/terreno e deve ser executado com jogo/servidor fechados. `document_road_sources.py` atualiza a proveniência após concluir a pesquisa. `create_road_materials.py` roda dentro do Editor. `Tools/road_check.ps1 -Packaged` testa as nove categorias renderizadas. Alterações de materiais exigem `Tools/package.ps1` com cook; a opção `--resume` da geração só reutiliza tiles cujas entradas não mudaram.

A coleta cobre Cidade Industrial, Itaú Power Shopping, ViaShopping Barreiro, Lindéia, Barreiro, Tirol, Jatobá e arredores. O ponto de início usa as coordenadas solicitadas pelo usuário: latitude -19.97414126328992, longitude -44.0440260662731. O carro fica na Rua Professora Josefina Wanderlei Azevedo, próxima ao ponto.
Config/start_location.json contém latitude/longitude/altura elipsoidal. `Tools/set_spawn_location.py LATITUDE LONGITUDE` preserva os tiles municipais, calcula a altura na malha existente e atualiza a origem em world.json e na configuração. Depois execute `Tools/prepare_npc_routes.py` e atualize os dados da distribuição com `Tools/verify_distribution.py --install-missing`.

Reprodução da coleta/geração:
1. `powershell -ExecutionPolicy Bypass -File Tools/Environment/install_python_deps.ps1`
2. `python Tools/download_region.py`
3. `python Tools/download_dem.py`
4. `python Tools/prepare_world.py`

Fontes, licenças e hashes em Data/*provenance.json e Data/Copernicus_DEM_License.pdf. Caches brutos e dados gerados permanecem no disco, fora do Git. Atribuição exibida no HUD. Não foram usadas imagens Google Maps/Street View.

## Testes CPU
`powershell -ExecutionPolicy Bypass -File Tools/Environment/test_core.ps1`
`python -m unittest discover -s Tests -p "test_*.py" -v`
Os testes geográficos exigem dados coletados e gerados; os de pipeline básico usam fixtures sintéticas.

## Espaço e limites
Instalações, dependências e caches do projeto em D:. Preservar mais de 50 GiB livres; scripts fazem checagem. A memória virtual do Windows permanece em C:, conforme configuração do computador.
Ver ARCHITECTURE.md, KNOWN_LIMITATIONS.md, ROADMAP.md e NEXT_STEPS.md para continuidade.

Para refinar os dados após `prepare_world.py`, execute `Tools/refine_spawn.py`, `Tools/prepare_npc_routes.py` e `Tools/enrich_landmarks.py` nessa ordem. A preparação dos contornos PBH usa `Tools/prepare_municipal_buildings.py`; por padrão ela gera uma camada de revisão, e `--install` aplica a camada já preparada ao mapa. A fonte e seus limites estão em `Data/references/survey.json` e `CREDITS.md`.

Para preparar a camada municipal de Contagem, execute `python Tools/fetch_contagem_buildings.py` e depois `python Tools/prepare_contagem_buildings.py` com as dependências geográficas. O primeiro comando verifica os identificadores e guarda o recorte da região em cache. O segundo prepara malhas separadas com contornos e alturas do serviço público, preservando as edificações OSM sobrepostas. A integração exige `--install` e deve ocorrer com o jogo e o servidor fechados. Mantenha `CREDITS.md` na distribuição para atribuição da fonte.

O modo online e o servidor neste PC são documentados em `NETWORK.md`. Para reconstruir o launcher e o serviço de contas independentes do Python do jogador, use `Tools/Network/build_launchers.ps1`. Leia `TEST_RESULTS.md` para distinguir verificações concluídas de testes pendentes.

A documentação de reprodução das camadas está em `método de expansão/00 - LEIA PRIMEIRO.txt`. O arquivo `24 - Ordem de reaplicação para expandir.txt` descreve a sequência e as adaptações necessárias: o expansor atual ainda não reaplica sozinho todas as melhorias do mapa.


## Checkpoint de desenvolvimento —27/11/2026

Pontes, túneis, escadas e caminhos estão em desenvolvimento. A nova camada NÃO está aprovada para distribuição: há conflitos no ajuste conjunto das alturas e a última geração ficou parcial. O pacote Windows local anterior permanece preservado. O repositório contém código e documentação do trabalho em andamento; Engine, brutos, mapas gerados, executáveis e contas de jogadores não fazem parte do Git. Para retomar com segurança, ler o último checkpoint de PROGRESS.md e o método27 na pasta método de expansão. Não instalar o overlay parcial nem interpretar uma auditoria antiga como aprovação dos arquivos novos.
