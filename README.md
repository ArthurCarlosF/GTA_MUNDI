# GTA MUNDI
Base C++ de um jogo planetário em Unreal Engine. Ainda não é uma versão jogável entregue.

## Ambiente
Alvo: Unreal Engine 5.5, Visual Studio 2022 com Desktop/Game Development C++, Windows SDK, Python 3.11 e Git.
Visual Studio 17.11, MSVC 14.41 e SDKs foram encontrados. Engine não consta no registro do Epic Launcher.
Não houve instalação de software nem acesso a contas.

## Preparar e abrir
1. Instalar/indicar Unreal Engine 5.5; conferir compatibilidade do compilador recomendado pela versão.
2. Na raiz: `powershell -ExecutionPolicy Bypass -File Tools/setup_unreal.ps1 -EngineRoot "D:\Epic Games\UE_5.5"` (ajuste caminho).
3. Abrir GTA_MUNDI.uproject e executar Play. WASD, mouse, espaço, Shift.
4. Para build: `powershell -ExecutionPolicy Bypass -File Tools/package.ps1 -EngineRoot "D:\Epic Games\UE_5.5"`.
Os comandos Unreal são preparados, mas não foram executados neste computador sem Engine.

## Região real
Config/start_location.json: definir configured=true, latitude, longitude, altitude_ellipsoid_m e radius_m.
Enquanto não houver coordenadas, o patch é um teste equatorial sintético, não Contagem.
Exportar dados OSM XML da região e executar `python Tools/geoworld.py caminho.osm --output Data/region.json`.
Não reutilizar o JSON de outra região ao alterar origem. Altitude é elipsoidal; elevação sobre nível do mar exige conversão de datum vertical.
Importador não baixa mapas automaticamente; não há dados reais incluídos ainda.

## Testes
`python -m unittest discover -s Tests -p "test_*.py" -v`
Compilar Tests/core_tests.cpp com MSVC /std:c++17 /EHsc e executar o binário.
Ver TEST_RESULTS.md para resultados e lacunas.
