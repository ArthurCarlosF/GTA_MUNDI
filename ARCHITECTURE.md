# Arquitetura atual

## Referenciais planetários
PlanetCore é C++ portátil: WGS84 geodético↔ECEF, referencial ENU, parâmetros do corpo, gravidade radial mu/r², IDs de tiles e forças de suspensão/pneus. Todos os valores globais são double/metros; Unreal usa centímetros. Frame.geographic não pressupõe mundo plano.
O runtime usa Large World Coordinates e rebasing de origem a cada deslocamento horizontal de 2 km. O offset de UWorld::OriginLocation participa de todas as conversões. Os tiles têm origem ENU própria; a ponte para Unreal inverte o eixo norte para East/South/Up, preservando a orientação geográfica.
Body parametriza semieixo, achatamento e mu. Registro de vários corpos, rotação, atmosfera física e mudança contínua entre referenciais ainda precisam evoluir.

## Geografia real e compilação offline
Tools/download_region.py coleta 16 extratos OSM em série e une objetos por tipo/ID/versão; fontes e hashes registrados. Bounding box: oeste -44.095, sul -20.045, leste -43.99, norte -19.93.
Copernicus GLO-30 fornece DSM; PROJ/NGA EGM2008 corrige alturas: h_elipsoidal = H_ortométrica + N. O mosaico evita descontinuidades de interpolação entre arquivos DEM.
Tools/prepare_world.py usa shapely/GEOS para multipolígonos, interiores e triangulação restringida, scipy para consulta de ruas e pyproj como referência independente de testes.
Terreno: grid global de amostragem ~17 m, dividido em tiles de 0.005 grau, 33x33 vértices. O ECEF produz curvatura real. O relevo é DSM, não levantamento de solo; o terreno é suavemente ajustado perto das amostras de vias.
Ruas são buffers em metros subdivididos e recortados exatamente nas bordas dos tiles. Footways/cycleways usam larguras menores. Larguras/alturas ausentes são estimadas explicitamente.
Edificações extrudam contornos, inclusive interiores de multipolígonos suportados, e pertencem ao tile do ponto representativo para evitar duplicação. Fachadas não são fotografias.

## Unreal runtime
Um módulo GTA_MUNDI inicial mantém o build pequeno. Subpastas/classes isolam PlanetCore, geografia/streaming, personagem, veículo, controlador, HUD e testes. Separar plugins quando os contratos amadurecerem.
AGeoWorldActor lê world.json; carrega um tile a cada atualização de 0.08s perto do jogador e descarrega longe com histerese. Malhas e colisões usam ProceduralMeshComponent. Há persistência de construções removidas por ID OSM em Saved/game_state.json, com escrita temporária antes da substituição.
ExpandWorld altera o limite regional dentro da cobertura já compilada. Visit procura marcos por nome. Geração de novas áreas além do pacote é offline; não existe download ilimitado durante a jogatina.
APlanetCharacter usa CharacterMovement com SetGravityDirection, câmera de terceira pessoa e Manny e AnimBlueprint oficiais dos templates da Engine; há geometria simples de fallback.
APlanetVehicle usa corpos rígidos Chaos nativos com quatro suspensões por raycast, círculo de atrito, aceleração, frenagem, ré e esterçamento. Entrada/saída troca a posse do controlador e verifica espaço livre no desembarque. Este veículo não usa skeletal mesh nem ChaosWheeledVehicle; não alegar validação dinâmica antes dos testes Unreal.
World Partition e PCG não estão ativos: o protótipo usa tiles procedurais próprios. ChaosVehiclesPlugin habilitado como opção de evolução.

`APlanetWorldState` inicializa o mesmo referencial e os tiles locais no servidor e nos clientes. No servidor, a área ativa é a união das vizinhanças dos jogadores; no cliente, são os tiles do jogador local. O multiplayer mantém a origem regional comum e usa Large World Coordinates, enquanto o modo sozinho pode rebasear. IDs de construções removidas são replicados e persistidos no servidor.

Personagens usam a replicação de movimento da Unreal. O servidor concede posse de veículos, valida proximidade e aplica a física e as entradas de condução. Pedestres são simulados no servidor sobre rotas amostradas de vias OSM; desvio local evita obstáculos e veículos próximos. O cliente recebe o estado visual e o movimento dos NPCs. O primeiro conjunto de rotas fica perto da área inicial.

O serviço de contas usa SQLite, scrypt e HTTPS. O launcher confirma o certificado por um convite fornecido pelo anfitrião. Cada login gera identificador, prova e chave AES-GCM independentes; o jogo exige criptografia da conexão e consome a prova no servidor. Os arquivos privados do serviço ficam fora da pasta distribuída. A validação de conexão externa é independente dos testes de protocolo em loopback.

## Recursos do computador
Engine em D:\UE_5.5. Toolchain MSVC 14.38 verificada por SHA-256, isolada em Dependencies/MSVC. Uma junction de descoberta no Visual Studio aponta para D:, sem copiar o toolchain para C: nem alterar versões existentes.
Scripts direcionam TEMP e DDC para o projeto e limitam compilação a duas ações. disk_guard.py preserva a reserva de 50 GiB em D:; C: ainda contém memória virtual e arquivos do Windows.
