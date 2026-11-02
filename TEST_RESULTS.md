# Testes executados — 2026-11-02

## C++ real, MSVC 14.38
Comando: `powershell -ExecutionPolicy Bypass -File Tools/Environment/test_core.ps1`.
Resultado da execução mais recente: **86 checks passed**, compilação e processo concluídos com exit 0.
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

## Ainda não executado
Compilação UHT/Unreal, smoke test PlayableSmoke, teste visual, colisões em runtime, direção/entrada/saída reais, desempenho/FPS/memória GPU e executável empacotado.
Smoke automatizado escrito em Source/GTA_MUNDI/Private/Tests/PlayableSmoke.cpp e Tools/smoke_test.ps1; não declarar aprovado antes de ler relatório.
