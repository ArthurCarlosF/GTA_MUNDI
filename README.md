# GTA MUNDI — Cidade Industrial / Barreiro

Projeto Unreal Engine 5.5.4 em C++, com base planetária e dados reais de Contagem/Belo Horizonte.
**Consulte PROGRESS.md e TEST_RESULTS.md para saber exatamente o que foi executado. Código escrito não equivale a build jogável validado.**

Para jogar neste PC, abra `INICIAR_JOGO.cmd`. A distribuição testada está em `Build/Windows`. Para hospedar uma sessão, abra `INICIAR_SERVIDOR.cmd` e siga `NETWORK.md`.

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

As ruas têm uma camada própria de pavimento, cruzando OSM e os cadastros municipais. Materiais diferenciam asfalto, concreto, terra e outras categorias onde há informação; pavimento sem tipo conhecido usa acabamento neutro. Larguras explícitas e estimativas por meios-fios ficam identificadas. Junções são unificadas e canteiros municipais são recortados. Isso ainda não reproduz toda a pintura, as calçadas ou os detalhes reais de cada via, e não implanta tráfego NPC. Fontes em `Data/references/roads_sources.json`, lacunas em `Artifacts/road_fidelity_report.json`.

Reproduzir a camada sem regenerar prédios/terreno: `python Tools/fetch_road_sources.py`, `python Tools/prepare_roads.py`, `python Tools/validate_roads.py`, `python Tools/prepare_roads.py --install-only` e `python Tools/prepare_road_qa.py`. `Tools/create_road_materials.py` deve ser executado como script Python do Editor para preparar os materiais. `Tools/road_check.ps1` valida trechos renderizados; `-Packaged` usa a distribuição Windows. Depois de alterar materiais, executar `Tools/package.ps1` com cook, sem `-ReuseCooked`. A retomada `prepare_roads.py --resume` só pode reutilizar tiles quando as entradas não mudaram.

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
