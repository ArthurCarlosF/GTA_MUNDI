# Retomada após pausa de27/11/2026

Prioridade: concluir pontes/túneis/escadas/caminhos. Trabalho EM ANDAMENTO; não marcar X. Ler o último checkpoint em PROGRESS.md e método de expansão/27 - Pontes túneis escadas caminhos e altimetria.txt antes de executar comandos. O estágio de conexões está parcial e NÃO deve ser instalado; pacote Windows segue na versão anterior validada. Resolver a inviabilidade da solução conjunta de alturas, regenerar integralmente, auditar e executar os novos testes nativos integrais/bidirecionais e de carro antes de empacotar. Usuário pediu pausar, publicar checkpoint no GitHub e desligar; aguardar seu pedido de continuar.

O texto abaixo é histórico da conclusão das ruas, anterior ao início da camada de conexões.

# Próxima tarefa prioritária

Ruas e organização viária concluídas em 21/11/2026 pelo critério do usuário e marcadas [X]. Camada instalada e validada nas 504 áreas, com 1.467 referências fotográficas aproveitáveis, meios-fios, calçadas mapeadas e pintura local. Mantidos ponto exato, terreno/edificações, protagonista e minimapa. Evidências e lacunas em `RELATORIO_RUAS.txt`, `Artifacts/road_runtime_validation.json` e `Data/references/road_source_inventory.json`.

Próximo item do TXT: pontes, túneis, escadas e caminhos. Ainda não iniciado nesta conclusão das ruas. Usar fontes de altura/níveis e estruturas reais, construir conexões e validar passagem/colisões antes do X. Permanecem oito caixas, duas marcadas (personagem e ruas) e seis pendentes.

Na futura circulação, consumir os contornos `curb_alignment.polygon` dos trechos corrigidos para manter carros dentro das bordas. O traçado OSM original pode estar deslocado; os caminhos marcados `centerline_is_route=false` são referências do HUD, não rotas prontas. Preservar os corredores de estacionamento conferidos nesta correção.

Critério de conclusão de TODOS os itens: esgotar as fontes automaticamente consultáveis e aproveitáveis, implementar o que elas permitirem e validar no jogo. O X não exige fidelidade de 100%; registrar aproximações e dados dependentes do usuário. O inventário de ruas delimita as fontes identificadas sob o acesso atual, sem alegar esgotar toda informação na internet ou atualizações futuras.

Minimapa aéreo concluído e validado no executável em 19/11/2026, acompanhando personagem e carro, com fotos reais e norte fixo. Precisa de internet para carregar a imagem; fontes/datas podem diferir do Google Maps. Captura em `Artifacts/minimapa.png`.

1. Preservar mais de 50 GiB livres em D: e manter os arquivos de outros projetos. A Unreal 5.5.4 já está instalada em `D:\UE_5.5`.
2. Jogar sozinho por `INICIAR_JOGO.cmd`. O pacote validado em `Build/Windows` contém o mapa PBH e GeoContagem, o executável, os programas de rede e os pré-requisitos. `PlayableSmoke`, `WorldSmoke`, `NetworkSmoke`, os 25 testes Python e a medição da cena inicial já foram registrados.
3. Aplicar as duas regras do Firewall do Windows com elevação. Verificar o encaminhamento do roteador quando houver endereço externo alcançável.
4. Testar o convite a partir de outro computador na rede local e depois de outra conexão de internet. Registrar o alcance em `TEST_RESULTS.md`.

Roteiro de refinamento. Calibrar vias, pontes e túneis. Levantar materiais e dimensões de fachadas. Ampliar a variedade de NPCs, a persistência e a escala do streaming. Viagens espaciais exigem LOD planetário, atmosfera física e mudança de corpo e referencial.
