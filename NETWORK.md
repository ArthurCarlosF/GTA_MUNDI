# Servidor GTA MUNDI no próprio computador

O modo de rede foi implementado para um servidor dedicado neste PC e até oito jogadores. O modo sozinho continua acessível por `INICIAR_JOGO.cmd`. A validação do pacote, da sessão com dois clientes e da conexão pela internet deve ser registrada em `TEST_RESULTS.md` antes de anunciar a entrega.

1. Depois de construir o pacote Windows, abra `INICIAR_SERVIDOR.cmd` no PC anfitrião. O convite usa o IPv4 local. Para divulgar um endereço externo, execute `INICIAR_SERVIDOR.cmd -AdvertisedHost ENDERECO_PUBLICO`. Nessa configuração, `servidor-lan.json` contém o convite para a rede local.
2. Entregue aos jogadores a distribuição `Build/Windows` e o arquivo público `Saved/Network/servidor.json`. Eles abrem `GTA_MUNDI_Entrar.exe`, carregam o convite, criam uma conta ou entram com uma existente e iniciam o jogo. Para restringir novos cadastros, reinicie o servidor com `-ClosedRegistration`.
3. Para internet, anuncie um IP público alcançável ou o nome DNS correspondente. O roteador deve encaminhar UDP 7777 (jogo) e TCP 18765 (contas HTTPS) para o PC, com regras de firewall limitadas a esses programas e portas. O convite registra a porta de contas selecionada. Valide o acesso com um jogador em outra conexão. Em CGNAT, pode ser necessário um IP público do provedor ou outro meio de conexão acordado com o usuário.

`Tools/Network/configure_firewall.ps1` pode ser executado por um administrador após empacotar. As regras são limitadas aos dois executáveis no perfil Particular e, por padrão, à rede local. Use `-Internet` para permitir jogadores externos nas mesmas duas portas.

Senhas são armazenadas como verificadores scrypt com salt, e o cliente confirma o certificado indicado no convite antes de enviar credenciais. A conta emite um identificador, uma prova de uso único e uma chave independente para criptografia AES-GCM da Unreal. A senha e a chave de sessão não são argumentos do jogo. O servidor consome o ticket e impede reutilização. A identidade do mapa é comparada com o pacote do jogador.

O diretório `Saved/NetworkServer` é privado do anfitrião e contém banco de contas, chave TLS e acessos temporários. Compartilhe só a distribuição do jogo e o convite público. Não distribua esse diretório. Use uma senha própria para o jogo. Se o certificado mudar, distribua um novo convite por um canal conhecido.

## Teste isolado de desenvolvimento

`python Tools/Network/network_smoke.py` lança três processos reais da Unreal em loopback: um servidor, um jogador que dirige e um observador. Usa contas e certificado temporários e testa rejeição de acesso inválido, expirado e reutilizado. Após o cook, `--packaged` repete o teste usando o binário do pacote. Não abre portas públicas e não altera contas reais.

Relatórios de cada processo ficam em `Saved/NetworkTests`; os testes de conta e HTTPS em `Tests/test_accounts.py` e `Tests/test_login_https.py` independem da Unreal.
