# GTA MUNDI — regras de continuidade
Leia PROGRESS.md e TEST_RESULTS.md antes de continuar. Preserve implementações existentes.
Unreal Engine 5.5 é o alvo inicial; não substituir o motor. C++17 no núcleo portátil.
Coordenadas planetárias em metros/double; Unreal local em centímetros. Nunca converter ECEF em float.
Região autorizada: Cidade Industrial, ViaShopping, Itaú Power, Lindéia, Barreiro, Tirol e Jatobá. O ponto inicial foi atualizado por solicitação explícita do usuário em 18/11/2026; usar Config/start_location.json. Não presumir que essas coordenadas correspondam à casa do usuário.
Executar testes após mudanças. Nunca declarar gameplay ou build validado sem Engine e execução.
Em 2026-11-02 o usuário autorizou instalação/reparo e o processo completo. Preservar mais de 50 GiB livres em D:; nunca apagar arquivos de outros projetos. Não pedir novamente autorização rotineira já concedida.
Engine escolhida pelo usuário: 5.5.4 em D:\UE_5.5. Não mover a instalação sem necessidade. Login é realizado pelo usuário; nunca solicitar senha no chat.
Credenciais e serviços pagos não estão autorizados implicitamente.
PLANO_EMBELEZAMENTO.txt é o checklist do usuário. Só marcar [X] quando o item estiver implementado por completo e validado no jogo. Não marcar os outros itens ao concluir apenas um deles.
