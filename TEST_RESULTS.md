# Testes executados — 2026-11-02

## C++ real, MSVC 14.38
Comando: `powershell -ExecutionPolicy Bypass -File Tools/Environment/test_core.ps1`.
Resultado da execução mais recente: **90 checks passed**, compilação e processo concluídos com exit 0. Os limites de velocidade de avanço e ré também foram verificados.
Cobertura: referências WGS84 equador/polo, ECEF↔ENU em double, inversão geográfica em 60 combinações de latitude/longitude/altitude incluindo grandes altitudes, gravidade radial e inverso do quadrado, base ortogonal, curvatura, IDs negativos/bordas, rebasing e frames vizinhos.
Forças de veículo: suporte estático da suspensão, ausência de força de tração sem contato, amortecimento, aceleração/ré/frenagem, oposição ao deslizamento e círculo de atrito. São testes das funções usadas pelo carro, não validação de condução na Engine.

## Python e dados reais
Comando: `python -m unittest discover -s Tests -p "test_*.py" -v`.
Resultado: **10 testes passaram**, 26.983s na primeira execução ampliada.
Cobertura: importador fixture, referências ausentes, seleção/cache/persistência, validação de raio, OSM regional real com marcos solicitados e IDs únicos, comparação com PROJ EPSG:4979→4978 <1 µm, continuidade DEM/geóide e reconstrução ECEF de bordas de tiles <0.1 mm, índices de malha válidos e ausência de IDs duplicados no conjunto gerado até a execução.
Reexecução final com pacote completo: **11 testes passaram em 25.268s**. Todas as 963 bordas compartilhadas entre os 504 tiles foram reconstruídas em ECEF; maior desvio: **0.000013960 m** (aproximadamente 14 µm). Manifesto/origem e todos os índices/IDs de construções também foram validados.
Avisos de depreciação affine/rasterio foram emitidos, sem falhas de teste.

## Tentativas e problemas corrigidos
MSVC original 14.41 falhou por ausência de cmath. O toolchain isolado 14.38 resolveu; biblioteca oldnames foi obtida do payload correspondente da mesma versão.
Criação inicial da junction sem elevação recebeu acesso negado; script elevado foi autorizado pelo usuário e o caminho include/cmath foi verificado como existente depois.
Overpass retornou 502/406/timeout; coleta real foi concluída pela API OSM, com 16 extratos limitados e merge por IDs.
Primeira interpolação DEM/geóide falhou em bordas de arquivos; mosaico e margem do recorte corrigiram o caso, e testes de continuidade passaram.

## Execução na Unreal 5.5.4
A instalação terminou em D:\UE_5.5. O projeto compilou e ligou com sucesso; Bootstrap.umap e o material procedural foram salvos. AnimationData/ACL foram habilitados para os assets oficiais Manny, corrigindo a inicialização.
O teste PlayableSmoke já executou caminhada, salto, gravidade radial, entrada, posse, colisões e desembarque. A primeira falha de desembarque foi corrigida procurando uma posição livre na direção radial. O teste de direção ainda não está aprovado: as chamadas diretas de entrada eram sobrescritas pelos eixos de teclado a cada frame. A versão atual usa eventos reais de teclas mantidas e está em recompilação.
O relatório mais recente anterior à correção acusou falhas de aceleração e curva. Não declarar condução validada antes de obter um novo relatório Success.
Teste visual, benchmark Unreal e executável empacotado permanecem pendentes.
Expansão: seis testes de pipeline passaram após a adição do planejador de cobertura. `Tools/expand_world.ps1 -RadiusMeters 1000` foi executado e preservou o pacote existente ao reconhecer que o raio já estava coberto; não foi baixada uma nova área nesse teste.
Benchmark de entrada inicial executado: 28 tiles, 301 prédios, 269555 vértices, 139377 triângulos, 16883170 bytes JSON, 6.969s para ler/parsear com tracemalloc, pico Python 59263574 bytes. Não é FPS nem memória Unreal; relatório em Artifacts/scene_input_benchmark.json.

Novo relatório: GTA_MUNDI.PlayableSmoke = Success, 02/11/2026 19:23:53 (São Paulo). Acelerou, freou, fez ré e curva (162.03 graus, 41.74 km/h ao fim), permaneceu na vertical, desembarcou e restaurou posse/visibilidade/colisão. Entradas de condução foram eventos reais do PlayerController. Relatório em Saved/TestReports/index.json.

Reexecução 02/11/2026 19:56:26: PlayableSmoke Success, incluindo inspeção das normais nos ProceduralMeshComponents reais após correção de winding. Condução aprovada novamente (curva170.11 graus;45.82km/h ao fim).

Em 02/11/2026 21:03:44, `PlayableSmoke` passou com o novo estado de mundo, cálculo linear de normais e a primeira integração de rede. O log registrou oito NPCs criados em rotas OSM; essa execução ainda não tinha a nova asserção de movimento de NPC. A versão seguinte inclui esse teste e o teste criptografado com dois clientes.

Contas: **7 testes passaram** (scrypt/salt, senha não armazenada, nomes inválidos/duplicados, rejeição de credenciais, expiração, aleatoriedade e limites). HTTPS: **4 testes passaram** usando conexões reais de loopback e confirmação da identidade do servidor. Estes testes não comprovam a conexão UDP da Unreal nem acesso externo.

Fidelidade: **2 testes passaram** para quatro posições OSM das chaminés e três contornos do ViaShopping com faixas e cores distintas. A fotografia foi observada; Street View teve timeout. Acervo municipal PBH identificado e arquivo CSV de 201.778.709 bytes verificado contra MD5 publicado A667B79A21806AD80ECBBA286FADAF96. Catálogo WFS confirma EPSG:31983.

Desempenho: captura WindowsEditor 00002 confirmou o cenário e um NPC; teste após 120 s marcou 2,69 FPS, 59 amostras, p95 597 ms, 28 tiles, aproximadamente 1.548 MiB físicos. Uma captura de alta resolução ocorreu dentro da janela e causou uma pausa de 14,3 s; o resultado não aprova fluidez. Corrigidos o horário da captura (posterior à medição) e o perfil leve para próxima execução. Encontrada também ligação incorreta do material, em correção pelo script do editor.

## Retomada em 03/11/2026

- `setup_unreal.ps1` confirmou que o alvo nativo do editor estava atualizado.
- PyInstaller concluiu os dois executáveis de rede. O teste isolado de `GTA_MUNDI_Contas.exe` confirmou o certificado indicado no convite, consultou o status e fez cadastro e login por HTTPS. Os dois acessos emitiram tickets distintos. Relatório `Artifacts/frozen_accounts_test.log`. A interface gráfica do launcher ainda precisa de validação.
- A camada pública Edificação do GeoContagem retornou 126.357 identificadores distintos no recorte. Os registros das 85 páginas foram confrontados com o índice de IDs e gravados com SHA-256 no manifesto do cache. A geração de malhas ocorre em estágio separado do mapa jogável.
- A versão com reaproveitamento de vértices no preparador municipal produziu as mesmas coordenadas, cores e índices da anterior numa malha de telhado com pátio interno e paredes. O novo importador também permite registrar a fonte da altura em cada seção.
- Os 25 testes Python passaram em 113,626 s, com as 963 bordas de tiles verificadas. Maior desvio ECEF de 0,000013960 m.
- A Unreal salvou `M_World` com a entrada de cor ligada às cores dos vértices. O comando terminou com zero erros e sete avisos sobre plugins opcionais e API em desuso. A próxima verificação visual vai medir as cores renderizadas e a fluidez.
- Camadas preparadas separadamente do mapa. PBH, 113.373 edificações em 181 tiles. GeoContagem, 114.070 em 127 tiles. Os números excluem os registros filtrados por sobreposição, tamanho, altura ou limites do recorte.
- `PlayableSmoke` concluiu às 07:35:03 com resultado Success, na versão anterior à união das malhas de tile. O relatório verificou oito NPCs criados e caminhada até pontos das rotas, além do personagem e do carro. Curva medida de 171,84° a 45,76 km/h no fim.
- Primeira execução do servidor e dois clientes falhou na criação de `GameNetDriver`. A definição da Unreal usa `OnlineSubsystemUtils.IpNetDriver`, módulo que estava desabilitado no projeto. O módulo foi habilitado e o script passou a aguardar o log de escuta na porta UDP exata. A validação de sessão criptografada continua pendente.
- O verificador de distribuição rejeitou uma cópia alterada com tamanho idêntico, uma origem divergente do manifesto e uma chave privada dentro da distribuição. A cópia de teste foi restaurada por substituição atômica. O novo `GTA_MUNDI_Contas.exe` recusou iniciar sem diretório de estado separado e passou novamente cadastro e login HTTPS em loopback.
- A união das malhas fixas compilou. Com a camada PBH instalada, o teste inicial não confirmou deslocamento e progresso dos NPCs pela posição no último quadro. O teste seguinte acompanhou a maior distância ao longo da execução e a diferença de pontos alcançados. No mapa com PBH e GeoContagem, `PlayableSmoke` passou às 07:51:26. Oito NPCs se deslocaram e seis avançaram pelas rotas. `WorldSmoke` passou às 07:52:18, incluindo descarregamento de tiles, ajuste de origem, reabertura do mapa e remoção preservada no diretório de teste.
- O conjunto de 25 testes Python passou novamente com as duas camadas instaladas em 207,550 s. O limite de desvio verificado nas 963 bordas continuou em 0,000013960 m. O recorte GeoContagem ficou com 114.066 volumes após o filtro de quatro sobreposições com a PBH. Uma consulta geométrica conferiu a área inicial do jogador e do carro e os primeiros trechos das oito rotas sem sobreposição com novas edificações.
- A sessão de teste das 07:45 aceitou dois jogadores, mas o observador falhou na checagem de deslocamento do carro. Foi corrigida a inicialização do freio quando o cliente assume o carro, e a leitura de velocidade no cliente passou a usar o movimento replicado. A próxima execução deve confirmar o deslocamento em todos os processos.
- Na sessão seguinte o observador ainda media zero deslocamento. A replicação física padrão foi substituída, nos clientes, pela aplicação da posição e rotação enviadas pelo servidor. O servidor continua responsável pelas forças e colisões do carro.
- `NetworkSmoke` passou às 08:00:09 nos três processos da Unreal, no mapa com PBH e GeoContagem. Dois jogadores entraram com contas HTTPS, e o cliente do motorista verificou AES-GCM. A sessão verificou NPCs em movimento, posse do carro, condução e desembarque. Deslocamento registrado de 8,34 m no servidor e de 8,10 m no observador. O motorista já registrava 4,30 m ao fim da fase de aceleração. O teste do servidor rejeitou ingresso sem ticket, malformado, expirado, com prova errada e reutilizado. Resultados por processo em `Saved/NetworkTests/20261103-075754`. A conexão foi em loopback no próprio PC.
- Uma auditoria das vias OSM identificou caminhos desde a Praça Antônio Mourão Guimarães até as proximidades de ViaShopping, ItaúPower, Lindéia, Barreiro, Tirol e Jatobá. Distâncias de 1,64 km a 6,32 km e vias alcançáveis entre 9 m e 58 m dos marcadores. Relatório em `Artifacts/route_connectivity.log`. A auditoria verifica conectividade das vias mapeadas. A condução completa desses trajetos ainda precisa de execução.
- A captura do editor em D3D11 mostrou a área inicial com terreno, vias, edifícios, personagem, carro e NPCs. O teste de captura usou `-RenderOffscreen`. A imagem de 1280×720 foi salva, e o editor falhou logo depois em D3D11RHI/SlateRHIRenderer. Essa execução foi durante o cook e não mediu fluidez. A próxima avaliação usa janela normal com o executável empacotado.
