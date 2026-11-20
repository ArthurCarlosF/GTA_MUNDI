# Próxima tarefa prioritária

Embelezamento: usuário escolheu o primeiro item pendente, ruas e organização viária. A camada das 504 áreas cruza OSM com pavimentação PBH/GeoContagem, meios-fios e canteiros. Mantém o ponto exato, as edificações municipais, o protagonista e o minimapa. Relatórios e lacunas em `Artifacts/road_fidelity_report.json` e `Artifacts/road_validation.json`; referências em `Data/references/roads_sources.json`.

Não marcar o item de ruas [X] enquanto faltarem comprovações de pavimento, larguras, faixas, pintura, calçadas e limites no mapa completo. São 13.170 registros, apenas 45 com largura explícita no OSM e 794 com largura derivada de meios-fios, ainda estimada. Quatro registros têm indicação de existência/ausência de pintura, sem definir o desenho completo. As 613 divergências de superfície por trecho permanecem identificadas. O uso de regras genéricas não certifica uma réplica real. Pontes, sinalização e circulação de NPCs continuam tarefas próprias, sem marcar seus itens por esta alteração.

Minimapa aéreo concluído e validado no executável em 19/11/2026, acompanhando personagem e carro, com fotos reais e norte fixo. Precisa de internet para carregar a imagem; fontes/datas podem diferir do Google Maps. Captura em `Artifacts/minimapa.png`.

1. Preservar mais de 50 GiB livres em D: e manter os arquivos de outros projetos. A Unreal 5.5.4 já está instalada em `D:\UE_5.5`.
2. Jogar sozinho por `INICIAR_JOGO.cmd`. O pacote validado em `Build/Windows` contém o mapa PBH e GeoContagem, o executável, os programas de rede e os pré-requisitos. `PlayableSmoke`, `WorldSmoke`, `NetworkSmoke`, os 25 testes Python e a medição da cena inicial já foram registrados.
3. Aplicar as duas regras do Firewall do Windows com elevação. Verificar o encaminhamento do roteador quando houver endereço externo alcançável.
4. Testar o convite a partir de outro computador na rede local e depois de outra conexão de internet. Registrar o alcance em `TEST_RESULTS.md`.

Roteiro de refinamento. Calibrar vias, pontes e túneis. Levantar materiais e dimensões de fachadas. Ampliar a variedade de NPCs, a persistência e a escala do streaming. Viagens espaciais exigem LOD planetário, atmosfera física e mudança de corpo e referencial.
