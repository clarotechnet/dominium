# Atlas - recuperacao de contexto invalidado (04/12/2026)

O incidente de 09:27 foi recuperado por reload da unica aba NetHome
existente; consulta real retornou em 4016ms. A causa observada foi
Extension context invalidated na ponte da extensao compartilhada.
Veja TOA_SESSION_STATUS_20261204.md.

Implementacao instalada em C:/DominiumRuntime/BrowserHealth-20261022:
atlas_context_recovery.py, test_atlas_context_recovery.py e hook em
browser_watchdog.py. A tarefa existente DOMINIUM - Browser Watchdog,
a cada 5 minutos, permanece com a mesma agenda e identidade.

Regras: somente um alvo Atlas HTTPS NetHome existente, pagina pronta,
sem formulario de senha visivel nem marcador de acao pendente. Dois
probes independentes do erro literal de contexto invalidado, Bot
confirmadamente offline por mais de 45s e mesmo alvo. Cooldown 15min
persistido antes de Page.reload, verificacao de saude apos reload.
Sem reload por timeout generico, login, aba ausente, Bot indisponivel,
acao pendente ou ambiguidade. Nao abre Chrome, reinicia extensao/Bot,
limpa sessionStorage ou toca a aba TOA. Estado gravado sem serial,
dados de clientes ou credenciais; lock evita execucoes concorrentes.

Validacao: 10 testes de cenarios simulados; probe real healthy;
instalacao conferida por SHA256; tarefa agendada executada e terminou
com codigo 0, estado healthy, last_reload_at=0. Atlas online,
fila vazia e TOA authentication_verified=true; motor automatico
thread_alive=true, degraded=false. Nao foi provocada falha em producao
para testar a recuperacao. O caminho de reload automatico foi testado
com mocks; reload real anterior recuperou o mesmo erro.

Backup: C:/DominiumRuntime/AtlasContextRecoveryBackup-20261204.
Hash original browser_watchdog.py:
fb8c4aacde9605bce39b1d31074f3cdc5e218def2c75a75a369e6e4e110e6eaa.
Hash instalado:
09b8bdb90d8f287688ac741d27f508d90b42b7bcdb78fbd1269dd9fc4b5cbdf9.
Helper: 3d16c946eec7f0b888c29d53a4fe2205686ef06789c254c32a7a6b081defb2e7.
Testes runtime: 7501dd9575d48ddf92fb3707b49b5afe95ad5471e7f90b9232e81629a5ffadb0.

Para reproduzir: aplicar patches/atlas-context-watchdog-20261204.patch
somente sobre a versao confirmada do watchdog, copiar helper para
o mesmo diretorio e adaptar import dos testes para o layout runtime.
Manter a tarefa existente. Se rollback necessario, restaurar o arquivo
original do backup; helper nao e chamado pelo watchdog anterior.

Pendencias distintas: importacao 09h parcial, Datalake separado
inativo, fila Cloudflare nao configurada no transporte ativo.
Nao repetir OS em tratativa nem ativar coletores concorrentes.
