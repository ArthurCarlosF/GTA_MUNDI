# Próxima tarefa prioritária

1. Preservar mais de 50 GiB livres em D: e manter os arquivos de outros projetos. A Unreal 5.5.4 já está instalada em `D:\UE_5.5`.
2. O mapa atual já inclui PBH e GeoContagem. `PlayableSmoke`, `WorldSmoke`, `NetworkSmoke` e os 25 testes Python passaram com as duas camadas. A sessão de rede usou o servidor e dois clientes neste PC.
3. Conferir `Artifacts/windows_package_current.log` para o empacotamento em andamento. Ao terminar, verificar as 504 regiões, o manifesto, o ponto inicial, as rotas e os executáveis em `Build/Windows`.
4. Testar o executável com `Tools/smoke_test.ps1 -Packaged`, `python Tools/Network/network_smoke.py --packaged` e `Tools/visual_check.ps1 -Packaged`. Registrar resultados e inspecionar a captura do cenário.
5. Executar `INICIAR_SERVIDOR.cmd` no anfitrião e verificar os convites. Concluir as conexões a partir de outra máquina da rede local e de uma rede externa.

Roteiro de refinamento. Calibrar vias, pontes e túneis. Levantar materiais e dimensões de fachadas. Ampliar a variedade de NPCs, a persistência e a escala do streaming. Viagens espaciais exigem LOD planetário, atmosfera física e mudança de corpo e referencial.
