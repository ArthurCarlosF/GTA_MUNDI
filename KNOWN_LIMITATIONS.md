# Limitações conhecidas

- O minimapa usa fotografias municipais reais por HTTPS, com datas diferentes das imagens do Google Maps. Precisa de internet e da disponibilidade/cobertura desses serviços. Não altera os modelos ou texturas do cenário 3D. O cache é de memória e não oferece mapa aéreo offline.

- A distribuição Windows passou nos testes de movimento, condução e NPCs. Streaming e persistência passaram na Unreal com o mesmo mapa municipal. A avaliação visual da cena inicial passou em janela normal.
- A cobertura segue o retângulo documentado, centrado na região industrial e incluindo os bairros e marcos solicitados segundo o OSM.
- Ruas cruzam OSM com cadastros de pavimento PBH/GeoContagem e meios-fios de Contagem. Materiais por categoria e larguras conferidas/derivadas substituem a faixa única anterior. Muitas vias ainda não têm tipo de pavimento, largura de pista, número de faixas, pintura ou velocidade confirmados. A derivação por meios-fios continua estimativa; o relatório `Artifacts/road_fidelity_report.json` distingue cada caso. O item de ruas permanece pendente de fidelidade. Os volumes de edificações vêm do OSM, PBH e GeoContagem; fachadas, telhados e interiores continuam aproximados ou pendentes.
- O relevo usa o modelo de superfície Copernicus de 30 m, que inclui vegetação e estruturas. O nivelamento de ruas é procedural.
- Junções de pavimento são unificadas e áreas de canteiros municipais são recortadas da pista. Isso não certifica alinhamento de todas as interseções. Pontes/túneis/layers, calçadas detalhadas, marcas viárias, rampas, escadas e rotatórias completas exigem refinamento. A direção e os limites existentes foram preservados nos dados, sem programar circulação NPC nem inventar placas/pintura ausentes.
- O protagonista usa um modelo humano licenciado da Microsoft Rocketbox, com pele, cabelo, roupas e três animações. Não há personalização do rosto/roupas nem atuação facial ou cinematográfica completa. Os pedestres continuam com Manny oficial; o carro ainda usa geometria simples. Pedestres com rotas OSM foram adicionados perto do início. Não há tráfego de veículos NPC, missões, combate ou conteúdo cinematográfico nesta base.
- A sessão criptografada com dois clientes passou na Unreal e no pacote Windows neste PC. Falta testar a rede local a partir de outro dispositivo e pela internet.
- A física Chaos com suspensão por raycast passou no teste jogável local. A circulação em toda a região e as interações em sessões longas ainda precisam de medição.
- Streaming usa leitura e criação incrementais no game thread; ainda não é pipeline assíncrono completo. Cache de geometria é offline. Não há expansão automática da fonte além dos tiles baixados.
- Rebasing regional foi implementado; atravessar todo o planeta e mudar entre planetas ainda requer troca de frame e LOD global.
- Persistência atual cobre construções removidas; posição/estado completo de veículo e personagem ainda não são salvos.
- O pacote de 03/11 atingiu 59,99 FPS na cena inicial anterior, parada, em DirectX 11 no perfil leve, e usou 733 MiB de RAM durante a medição. Esse resultado não mede o protagonista humano nem o novo ponto inicial. A fluidez durante a travessia da região e a memória de vídeo precisam de medição própria.
- Não apagar arquivos alheios para liberar espaço. Reserva do usuário: mais de 50 GiB livres em D:.
