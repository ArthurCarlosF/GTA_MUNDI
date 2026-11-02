# Resultados — 2026-11-02

Executado: `python -m unittest discover -s Tests -p "test_*.py" -v`.
Resultado: 5 testes passaram, 0.065s na primeira execução.
Cobertura: importação de segmento e prédio estimado, nós ausentes, tiles negativos, validação de raio, expansão/carregamento/descarregamento do conjunto de IDs e persistência em disco.
Fixture OSM sintética: valida o importador; não prova correspondência com ruas reais.

Tentativa C++: MSVC cl.exe 14.41 localizado e invocado. Falha C1083 em `cmath`: instalação sem diretório include da biblioteca padrão.
vcvars64.bat também falhou ao localizar vcvarsall.bat. Compilador instalado incompletamente.
Tests/core_tests.cpp contém 15 verificações matemáticas, mas NÃO foram executadas.
Não substituir a execução do C++ por uma cópia Python e alegar cobertura do mesmo binário.

Matriz dos requisitos:
1–5 coordenadas/precisão/gravidade: testes C++ escritos, bloqueados pelo MSVC incompleto.
6 orientação personagem: não executado em Unreal.
7 continuidade: IDs estáveis disponíveis; continuidade visual/geométrica não validada.
8–9 importação ruas/construções: testes CPU passaram; geração 3D não validada.
10 colisões: código de colisão presente, teste gráfico pendente.
11 entrada/saída veículo: não implementado.
12–13 tiles/persistência: testes standalone passaram; integração Unreal pendente.
14–15 memória/desempenho: não medidos; não há Engine/cenário real executado.

Nenhum build Unreal ou executável jogável foi produzido. Scripts de setup/build não executados.
