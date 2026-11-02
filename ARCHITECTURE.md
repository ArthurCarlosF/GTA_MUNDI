# Arquitetura
Source/GTA_MUNDI/Public/PlanetCore: matemática independente de Unreal, WGS84, ECEF, ENU, gravidade radial GM/r² e IDs geográficos.
Um módulo Unreal inicial reduz dependências cíclicas; dividir em plugins conforme contratos estabilizarem.
PlanetGameMode: configuração, patch elipsoidal com colisão procedural, importação do intermediário OSM.
PlanetCharacter: movimento nativo CharacterMovement, gravidade direcional, câmera e visual placeholder geométrico.
Tools/geoworld.py: OSM XML -> JSON determinístico; ruas segmentadas e caixas aproximadas de prédios, IDs preservados.
Tools/world_cache.py: protótipo independente de seleção de tiles/cache/persistência atômica; não conectado ao runtime.
Referencial atual ENU fixo por região. Doubles e transformação explícita preparam rebasing; origem flutuante dinâmica ainda não implementada.
Terrain: patch WGS84 com altura elipsoidal constante, sem DEM; não representa relevo real.
Estradas/prédios iniciais usam o referencial local aproximado; precisam orientação por vértice para regiões extensas.
World Partition/PCG: avaliados como integração futura; ainda não utilizados. Streaming planetary não deve depender de um único mapa plano.
Veículos: Chaos Vehicles escolhido para próxima etapa; plugin habilitado, veículo ainda não implementado.
Outros planetas: Body parametriza a, achatamento e mu; registro de múltiplos corpos, rotação, atmosfera e mudança de referencial ainda pendentes.
