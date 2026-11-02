# Próxima tarefa prioritária

1. Verificar espaço livre em D: antes de cada etapa, mantendo mais de 50 GiB. Não apagar outros projetos.
2. Confirmar fim da instalação em D:\UE_5.5 e existência de Engine/Build/BatchFiles/Build.bat. Não mover a Engine sem necessidade.
3. Confirmar fim de `python Tools/prepare_world.py`: Data/generated/world.json e Config/start_location.json devem existir e ter origem coerente. A geração pode levar vários minutos no HDD em paralelo à instalação.
4. Rodar novamente os testes CPU sobre o pacote completo.
5. Executar `powershell -ExecutionPolicy Bypass -File Tools/setup_unreal.ps1` e corrigir erros de compilação reais.
6. Executar `powershell -ExecutionPolicy Bypass -File Tools/smoke_test.ps1`; ler Saved/TestReports e Saved/Logs. Corrigir física/colisões/posse conforme evidências.
7. Abrir INICIAR_JOGO.cmd, verificar visualmente rua/relevo/prédios/câmera/carro e ajustar. Medir memória/FPS.
8. Empacotar com Tools/package.ps1; executar o build e documentar resultado. Só então declarar primeira versão jogável.

Roteiro posterior: calibração de vias e pontes/túneis, fachadas/modelos licenciados, personagem/animação melhorados, persistência completa e streaming assíncrono. Viagens espaciais requerem LOD planetário/atmosfera física/mudança de corpo e referencial; não estão entregues.
