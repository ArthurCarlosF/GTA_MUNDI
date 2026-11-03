# Limitações conhecidas

- O projeto já compila e abre na Engine. O smoke de condução ainda está em correção; pacote independente e inspeção visual permanecem pendentes.
- Cobertura geográfica é o retângulo documentado, não todo um círculo de 10 km nem todo o município. O mapa inclui os locais solicitados segundo OSM.
- Contornos e ruas seguem OSM, mas dependem da completude do mapeamento. Alturas/larguras sem tags são aproximadas; não há fachadas fotográficas, interiores ou reprodução de todas as casas.
- Copernicus é um modelo de superfície de 30 m, incluindo vegetação/estruturas. Não é levantamento topográfico atual de rua. Grading de ruas é uma aproximação procedural.
- Junções de vias são sobreposições de polígonos; pontes/túneis/layers, calçadas detalhadas, marcas viárias, rampas, escadas e rotatórias visuais exigem refinamento.
- O personagem usa Manny oficial; o carro ainda usa geometria simples. Pedestres com rotas OSM foram adicionados perto do início. Não há tráfego de veículos NPC, missões, combate ou conteúdo cinematográfico nesta base.
- A integração multiplayer, com contas e criptografia, precisa concluir a validação em dois clientes e no pacote. Alcance externo depende da rede do anfitrião e precisa de teste de outra conexão.
- Física Chaos customizada com raycasts precisa de ajuste e validação na Engine. Testes de forças isoladas não comprovam estabilidade do carro em jogo.
- Streaming usa leitura e criação incrementais no game thread; ainda não é pipeline assíncrono completo. Cache de geometria é offline. Não há expansão automática da fonte além dos tiles baixados.
- Rebasing regional foi implementado; atravessar todo o planeta e mudar entre planetas ainda requer troca de frame e LOD global.
- Persistência atual cobre construções removidas; posição/estado completo de veículo e personagem ainda não são salvos.
- Memória GPU, FPS, colisões e instalação empacotada precisam ser medidos. Perfil visual inicial reduz Lumen/Nanite para a RX550 de 4 GB.
- Não apagar arquivos alheios para liberar espaço. Reserva do usuário: mais de 50 GiB livres em D:.
