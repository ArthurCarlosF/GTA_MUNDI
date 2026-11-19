# Progresso — 2026-11-02

## Escopo e autorização
Trabalhar em D:\Projetos\GTA_MUNDI, preservar outros projetos e mais de 50 GiB livres em D:. Usuário autorizou instalações e reparo. Região ampliada explicitamente para Cidade Industrial, Itaú Power, ViaShopping, Lindéia, Barreiro, Tirol, Jatobá e arredores.

## Implementado nesta continuidade
- MSVC 14.38 recuperado de payloads oficiais Microsoft, SHA-256 verificado, isolado em D:. Junction de descoberta criada com autorização de administrador; toolchain C++ funciona.
- 16 extratos reais OSM baixados e mesclados: 111760 nodes, 19425 ways, 682 relations. Não é dataset sintético.
- Quatro tiles Copernicus GLO-30 e geóide NGA EGM2008 obtidos; interpolação em mosaico e conversão de alturas implementadas.
- Compilador offline de tiles ENU com terreno elipsoidal/relevo, ruas, águas, áreas verdes e prédios com contornos/multipolígonos. Geração concluída: 504 tiles, 3442 edifícios, 18835 associações via/tile. Personagem e carro configurados na mesma via OSM Praça Antônio Mourão Guimarães (way:1545742537).
- Runtime Unreal escrito: streaming incremental/descarregamento, rebasing, colisões procedurais, persistência de remoções por ID, expansão limitada à cobertura, comandos de visita a marcos.
- Personagem geométrico humano simples com controles e animação procedural dos membros; carro de corpo rígido Chaos com suspensão/tire forces, troca de posse e desembarque com verificação de colisão.
- HUD, atribuição das fontes, scripts para mapa/material, compilação, smoke test e empacotamento.
- Preview cartográfico em Artifacts/coverage.png, explicitamente diagnóstico dos dados, não imagem do jogo.

## Validação executada
88 verificações C++ aprovadas. Onze testes Python aprovados sobre o pacote completo, mais novo teste de expansão aprovado no grupo de seis testes de pipeline. As 963 bordas compartilhadas foram verificadas; desvio máximo em ECEF 0.000013960 m. PROJ, datum vertical, IDs, índices e origem também validados.
UHT aprovou as classes e o primeiro build compilou todos os C++ do projeto, mas falhou ao ligar por delayimp.lib ausente. A dependência foi completada com o payload oficial CRT.Store; recompilação/ligação em andamento. Não há versão jogável comprovada ainda.
145 assets oficiais de personagem (401.1 MiB) preparados em Content/Characters, reproduzíveis pelo script de instalação de templates. Manny e seu AnimBlueprint foram integrados ao código; ainda não validados visualmente.

## Ambiente
Usuário selecionou Unreal 5.5.4 em D:\UE_5.5, instalação em andamento. Manifesto: core 32.01 GiB; opções selecionadas também incluem templates, starter_content e engine_source, total aproximado 36.5 GiB.
O C: ficou temporariamente quase cheio; arquivo de memória virtual do Windows ocupava cerca de 20.7 GiB e outros processos consumiam RAM. Não houve exclusão de arquivos, interrupção de serviços alheios ou alteração de memória virtual. C: depois voltou a cerca de 10.5 GiB livres.
Controle de tela do Epic Launcher retornou timeout; usuário concluiu login e iniciou instalação manualmente.

## Continuidade
Não recomeçar o projeto. Aguardar fim da Engine e da geração, executar Tools/setup_unreal.ps1, corrigir compilação e rodar smoke_test.ps1. Atualizar este arquivo e TEST_RESULTS.md com evidências reais.
Arquivos alterados: git status/diff mostram o conjunto; dados/caches ignorados permanecem em Data/raw, Data/generated e Dependencies.

## Atualização após conclusão da Engine
Engine 5.5.4 concluída em D:\UE_5.5, sem migração necessária. Build Editor compilado e ligado; mapa Bootstrap salvo. Núcleo portátil: 90 verificações aprovadas. Runtime usa Manny oficial e transformação ENU para East/South/Up na Unreal. PCH desabilitado devido à lentidão de leitura dos arquivos grandes neste ambiente.
O smoke executa o jogo real; desembarque/colisão foram corrigidos e passaram. A validação de aceleração/curva foi corrigida para segurar teclas pelo PlayerController; aguarda novo resultado. Versão executável e inspeção visual ainda pendentes. Não recomeçar nem reinstalar a Engine.

PlayableSmoke aprovado na Unreal às 19:23:53: caminhada, salto, gravidade, entrada/posse, aceleração/freio/ré/curva/vertical e desembarque. Visualização em andamento. A primeira chamada visual retornou cedo por semântica de programas GUI do PowerShell; processo continuou, script corrigido para aguardar.

## Continuidade de validação visual e pacote
Commit e571f6a registra o runtime que passou PlayableSmoke. Captura 00001 mostrou câmera correta, mas superfícies escuras. Detectada inversão de winding após reflexão ENU→ESU: Section agora troca os índices 1/2 antes de calcular normais. PlayableSmoke ganhou inspeção de normais reais de terreno. Sun/Sky movables corrigidos. CaptureAfter ignora look input para evitar movimentos do mouse de outras tarefas.
Benchmark inicial com 8s de warmup foi contaminado por carregamento (0.50 FPS/16 amostras; segunda execução 1 amostra de 52s). Não representa fluidez estabilizada. Primeiro relatório preservado em Artifacts/runtime_first_load_benchmark.json. Novo benchmark permite BenchmarkWarmup=120, janela de22s; visual_check agora aguarda160s de tempo de jogo e captura70s.
Unity foi explicitamente forçado pelo MinSourceFilesForUnityBuildOverride=1; Editor 4 ações, jogo9 em vez de24. Build do alvo GTA_MUNDI executável concluiu exit0 antes das últimas correções; UAT está preparando pacote com recompilação atualizada. Unreal Editor recompila, depois smoke e visual em sequência. Relatórios precisam ser verificados antes de marcar entrega pronta.

Atualização posterior: PlayableSmoke passou novamente às19:56:26 incluindo normais reais. Captura00001 já mostra câmera correta/terreno/carro/Manny; tons escuros motivaram correção de winding. Detectado também custo quadrático em UKismetProceduralMeshLibrary::CalculateTangentsForMesh (FindVertOverlaps por canto); substituído por acumulação linear de normais/tangentes para material sem normal map. Esta última otimização aguarda compilação e medição.
UAT encontrou conflito na primeira chamada paralela; segunda chamada iniciou cook Windows normalmente. package.ps1 agora usa -iterative nas próximas execuções e fixa MSVC14.38/uma ação. O primeiro cook estava em andamento quando a otimização de normais foi escrita; após concluir, recompilar/empacotar novamente para incorporar código novo. O Editor de captura anterior foi encerrado apenas após verificar projeto e flag CaptureAfter; nenhum processo de outro projeto foi encerrado.
INICIAR_JOGO.cmd passou a preferir Build/Windows/GTA_MUNDI.exe quando disponível, com fallback para Editor -game. Não declarar pacote pronto antes de testar staging Data/generated/Config e executar o binário.

## Retomada solicitada pelo usuário — 02/11/2026
Escopo: concluir pacote Windows; melhorar fidelidade com fontes reais; NPCs; contas e multiplayer LAN e internet, servidor neste PC. Não prometer réplica visual exata. Guardar >50 GiB em D: e preservar outros projetos.
Implementados: estado mundial compartilhado, veículo autoritativo, pedestres OSM, contas HTTPS/scrypt e handshake AES-GCM; launcher e scripts de servidor. Testes de contas 7 + HTTPS 4 aprovados; 2 testes dos marcos aprovados. Último PlayableSmoke aprovado às 21:03:44, com 8 NPCs criados; nova asserção de movimento e sessão de dois clientes ainda precisam de relatório. Build nativo criptografado compilou e ligou.
ViaShopping: três volumes com faixas baseadas em foto CC BY-SA; quatro chaminés nas posições OSM. PBH CSV 201.778.709 bytes verificado por MD5 publicado, EPSG:31983 confirmado; overlay preparado separadamente em Data/raw/municipal/overlay e ainda não integrado. Não alterar os tiles enquanto o teste de rede estiver lendo a versão atual.
Retomar pelos logs Artifacts/encrypted_build.log, npc_smoke.log, network_run.log, launcher_isolated_build.log e municipal_overlay.log. Pipeline lançado: setup com correção M_World, smoke NPC e teste real de rede. Se algum processo ainda estiver ativo, verificar seu resultado antes de iniciar outro. Depois validar material/desempenho, instalar overlay PBH e testar, empacotar e validar executável e rede. Internet externa ainda não validada; não foram abertas portas públicas.

## Retomada em 03/11/2026

- `M_World` salvo com as cores dos vértices. `PlayableSmoke` aprovado às 07:35, incluindo oito pedestres criados e movimento até pontos das rotas reais.
- Compilação do editor com `OnlineSubsystemUtils`, união das seções fixas por tile e teste de persistência passou. O primeiro teste de rede detectou a falta do driver e foi encerrado. O teste novo aguarda a porta UDP exata e isola as pastas de cada processo. Consulte `Artifacts/optimized_playable_smoke.log`, `world_smoke.log` e `network_retry.log` para o resultado desta rodada.
- O mapa atual contém 113.373 edificações PBH em 181 tiles. A cópia da base anterior está em `Data/raw/municipal/pre_pbh_tiles.zip`. O GeoContagem retornou 126.357 IDs no recorte, com cerca de 114 mil volumes aproveitados. Quatro sobreposições entre as duas bases foram detectadas e o importador agora aplica o filtro adicional. A etapa final de preparação está em `Artifacts/contagem_final_overlay.log`. O catálogo público de Contagem declara CC BY 4.0.
- Os dois launchers congelados foram produzidos. Cadastro e login por HTTPS passaram com o executável de contas, que exige estado separado da distribuição. A interface gráfica, o pacote Windows e as conexões por LAN e internet precisam de execução e conferência.
- D: mantém mais de 115 GiB livres nesta rodada. Dados, caches e relatórios de teste permanecem no projeto. Nenhuma porta externa foi aberta.

Atualização da rodada. Ambas as camadas estão instaladas no mapa, com 113.373 volumes PBH e 114.066 GeoContagem. Há cópias anteriores em `Data/raw/municipal/pre_pbh_tiles.zip` e `pre_contagem_tiles.zip`. `PlayableSmoke`, `WorldSmoke` e os 25 testes Python do mapa completo passaram. A sessão anterior aceitou dois jogadores e encontrou o freio inicial acionado no cliente que assume o carro. A correção compilou e a sessão seguinte está em `Artifacts/fullmap_network.log`. A compilação do alvo Windows corre em `Artifacts/standalone_game_build.log`. Depois de conferir esses dois resultados, preparar o pacote, medir o cenário renderizado e testar a distribuição e a conexão por rede externa.

Às 08:00, `NetworkSmoke` passou no servidor e nos dois clientes. A correção aplica as posições replicadas ao carro remoto e mantém a física no servidor. A compilação Windows iniciada antes da correção foi interrompida e substituída pelo empacotamento atualizado em `Artifacts/windows_package_current.log`. O processo segue com smoke do executável, sessão em rede empacotada e medição visual. O atalho `INICIAR_SERVIDOR.cmd` anuncia o IPv4 local e espera as duas portas antes de gerar convite. A porta padrão de contas agora é TCP 18765 porque 8765 está ocupada por outro aplicativo. O Firewall do Windows está ativo e as regras ainda precisam de aplicação por um administrador após a validação do pacote.

Às 08:22, `Build/Windows` estava montado e passou no `PlayableSmoke` do executável. A opção `-server` do alvo Game empacotado não criou a escuta. O processo de teste antigo foi encerrado. A correção usa `?listen` com `-HeadlessHost`, removendo o jogador local antes de abrir a região. `Artifacts/packaged_visual_check.log` registra a medição em janela do primeiro pacote. Em seguida, `Tools/package.ps1 -ReuseCooked` deve atualizar o executável sem recalcular as mesmas malhas e materiais. Consulte `Artifacts/windows_package_host.log`, `packaged_host_network.log` e `packaged_host_playable.log` para validar essa versão.

Às 08:31, a versão Windows com anfitrião passou tanto no modo solo quanto na sessão criptografada de dois jogadores. A janela de login abriu e o atalho do servidor abriu as portas UDP 7777 e TCP 18765 e gerou `Saved/Network/servidor.json`. A resposta HTTPS no IPv4 local foi validada com o certificado e o manifesto corretos. A configuração do Windows exige elevação para aceitar tráfego de outros dispositivos. A medição visual em janela normal atingiu 59,99 FPS e 733 MiB de memória na cena inicial parada. D: manteve 111,51 GiB livres.

O Windows retornou que a confirmação de administrador foi cancelada. As regras de firewall e o encaminhamento do roteador continuam pendentes. A consulta de estado do roteador não confirmou um IPv4 público. O executável de entrada da distribuição também passou no teste jogável. O servidor de verificação foi encerrado e pode ser iniciado por `INICIAR_SERVIDOR.cmd`. A distribuição e o convite local estão salvos, e a verificação externa exige a ação de administrador e outro dispositivo.

## Protagonista humano e novo início — 18/11/2026

Usuário pediu aparência humana realista com estilo urbano inspirado em GTA V, sem copiar personagens e sem trabalho de física. O protagonista usa agora `APlanetProtagonist`, derivado do personagem existente, com o modelo `Male_Adult_07_facial` da Microsoft Rocketbox sob MIT, texturas de 2048 px, cabelo com máscara, pele com normal map, camisa, jaqueta, jeans e tênis. Altura do modelo: 1,82 m. Locomoção idle/walk/run compatível, sem root motion. NPCs continuam usando o Manny anterior. Origem, hashes e licença integral estão em `Data/references/protagonist_sources.json` e `Data/licenses/Microsoft_Rocketbox_LICENSE.txt`.

O início usa exatamente latitude -19.97414126328992 e longitude -44.0440260662731, com altura elipsoidal de 975,852101 m calculada na malha de terreno carregada. O carro foi colocado na via OSM próxima, Rua Professora Josefina Wanderlei Azevedo. `Tools/set_spawn_location.py` atualiza configuração, origem e centros do manifesto sem regenerar as camadas municipais; estado anterior preservado em `Data/raw/spawn_backups`. Rotas locais de pedestres foram atualizadas.

Corrigidos a gravação explícita dos materiais após editar propriedades, o uso dos materiais em malhas esqueléticas e o processamento nativo dos dados do blendspace. A primeira captura falhou nesses aspectos; a captura seguinte confirmou a correção. Scripts reproduzíveis: `fetch_protagonist.py`, `import_protagonist.py` e `character_visual_check.ps1`.

Build do editor, seis testes geográficos, PlayableSmoke do editor e do executável Windows passaram. Novo pacote produzido em 173,39 s de BuildCookRun, com shaders do personagem, licença e dados conferidos. A sessão empacotada com servidor e dois clientes passou em `Saved/NetworkTests/20261118-185316`. Teste restrito ao próprio PC. Nenhuma alteração de firewall, roteador ou outros projetos nesta rodada. D: manteve cerca de 107 GiB livres.

As três vistas renderizadas do executável Windows foram inspecionadas em `Saved/CharacterVisualTests/20261118-185429-637`: corpo inteiro, rosto e câmera de jogo. Todas as execuções terminaram com código zero. Materiais, pose humana, pés sobre o chão, câmera e HUD das novas coordenadas confirmados. Capturas estáveis em `Artifacts/protagonista.png` e `Artifacts/protagonista_rosto.png`. Primeiro item do plano marcado [X] após essa validação; demais itens preservados [ ]. `INICIAR_JOGO.cmd` abre o pacote atualizado. Os testes foram encerrados; não foi deixado servidor de teste ativo.

## Minimapa aéreo — 18/11/2026

Usuário pediu minimapa no canto inferior direito com fotografia real da mesma posição que reconheceria no Google Maps. Implementado em `PlanetHUD` e `SatelliteMinimap`: fotografia georreferenciada via HTTPS, norte fixo, seta da posição/direção, 500 m de largura e escala de 100 m; segue o pawn possuído, inclusive carro. Velocímetro colocado acima do painel. Contagem 2023 por tiles públicos e PBH/Prodabel 2015 por WMS EPSG:3857. Atribuição/datas no painel e em CREDITS. Fonte e limites em `Data/references/aerial_sources.json`. Não usa imagens Google e não altera o cenário 3D.

Geometria do minimapa é double no núcleo portátil. `USatelliteMinimap` mantém até 64 texturas e quatro requisições simultâneas, valida tipo/dimensões/tamanho e transparência das imagens, usa HTTPS, limita repetição em falhas e cancela requisições ao destruir. Sem exportação em massa, sem armazenamento de fotografias no pacote; precisa de conexão e cobertura dos serviços públicos. Fora disso mostra imagem indisponível.

102 verificações C++ passaram, incluindo comparação independente PROJ do ponto solicitado, orientação norte/leste, escala Mercator, bordas e continuidade. Build Editor aprovado e `MinimapSmoke` aprovado em `Saved/MinimapTests/20261118-195227-883`, com fotos realmente carregadas, caminhada, troca para o carro, mudança de bairro e alinhamento após rebasing. Capturas inspecionadas mostraram fotos dos telhados, seta, escala e painel sem sobreposição ao velocímetro. A preparação do teste de bairro foi ajustada para nascer acima do relevo e aguardar o chão, pois a primeira captura de diagnóstico estava abaixo do terreno. Essa alteração é somente no teste.

Pacote Windows atualizado com `BUILD SUCCESSFUL`, BuildCookRun de 147,87 s, reaproveitando o cook anterior porque não há novos assets. As 504 regiões e a configuração foram verificadas. `Artifacts/minimap_windows_package.log`.

Conclusão em 19/11/2026. `Tools/minimap_check.ps1 -Packaged` passou em 31,56 s no executável Windows, incluindo a preparação corrigida do teste de bairro e apoio do personagem no chão. Três capturas observadas em `Saved/MinimapTests/20261119-104219-050`: posição inicial, carro e bairro do Jatobá. Cache final de 20 texturas e nove camadas visíveis. A variante `-NoNetwork` também concluiu com código zero, mostrando imagem indisponível sem travar nem simular uma fotografia; isso desabilita o carregamento no processo de teste, sem desconectar a rede do PC. Capturas estáveis em `Artifacts/minimapa.png`, `minimapa_carro.png` e `minimapa_bairro.png`. Referências de origem copiadas para o pacote. O atalho abre o executável atualizado; não foram deixados jogos ou servidores de teste ativos. Checklist preservado sem marcar outros itens. D: manteve 106,46 GiB livres.
