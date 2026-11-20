# Próxima tarefa prioritária

Embelezamento: usuário escolheu o primeiro item pendente, ruas e organização viária. A camada das 504 áreas cruza OSM com pavimentação PBH/GeoContagem, meios-fios e canteiros. Mantém o ponto exato, as edificações municipais, o protagonista e o minimapa. Relatórios e lacunas em `Artifacts/road_fidelity_report.json` e `Artifacts/road_validation.json`; referências em `Data/references/roads_sources.json`.

Critério de conclusão atualizado pelo usuário em 20/11/2026, válido para TODOS os itens do TXT: esgotar as fontes automaticamente consultáveis e aproveitáveis, implementar o que elas permitirem e validar no jogo. O X não exige fidelidade de 100%; registrar as aproximações e os dados que dependerão do usuário. A próxima etapa de ruas é concluir o inventário/pesquisa das fontes e aproveitar as melhorias automáticas restantes; ainda não foi demonstrado seu esgotamento, portanto nenhuma nova caixa foi marcada. Permanecem as metas de fidelidade, inclusive para ônibus, sinalização e os demais itens.

Minimapa aéreo concluído e validado no executável em 19/11/2026, acompanhando personagem e carro, com fotos reais e norte fixo. Precisa de internet para carregar a imagem; fontes/datas podem diferir do Google Maps. Captura em `Artifacts/minimapa.png`.

1. Preservar mais de 50 GiB livres em D: e manter os arquivos de outros projetos. A Unreal 5.5.4 já está instalada em `D:\UE_5.5`.
2. Jogar sozinho por `INICIAR_JOGO.cmd`. O pacote validado em `Build/Windows` contém o mapa PBH e GeoContagem, o executável, os programas de rede e os pré-requisitos. `PlayableSmoke`, `WorldSmoke`, `NetworkSmoke`, os 25 testes Python e a medição da cena inicial já foram registrados.
3. Aplicar as duas regras do Firewall do Windows com elevação. Verificar o encaminhamento do roteador quando houver endereço externo alcançável.
4. Testar o convite a partir de outro computador na rede local e depois de outra conexão de internet. Registrar o alcance em `TEST_RESULTS.md`.

Roteiro de refinamento. Calibrar vias, pontes e túneis. Levantar materiais e dimensões de fachadas. Ampliar a variedade de NPCs, a persistência e a escala do streaming. Viagens espaciais exigem LOD planetário, atmosfera física e mudança de corpo e referencial.
