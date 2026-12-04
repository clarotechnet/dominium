# TOA - verificacao de sessao, candidata 04/12/2026

Apos deploy do Worker versao 8, GET /health retornou 200 com o User-Agent
do DOMINIUM; nao houve alteracao do Worker nesta etapa. O transporte local
reportou autenticado quando consultas retornavam 503
(toa_resposta_busca_invalida) e a tela de login estava presente.
Causa confirmada em TOASecondarySession.public_state:
authenticated=connected, sem verificar a pagina.

O operador fez login manual. Duas consultas reais somente leitura
retornaram 2 OS cada, inventario 0/10 e materiais 0/9, validacao sem
erros, tempos 531/469 ms. A terceira foi bloqueada por
multiple_toa_activities; preservado o bloqueio, sem selecionar OS por
suposicao. Nenhuma baixa ou movimentacao.

Candidata: probe CDP somente leitura, restrito ao endpoint local e ao
adaptador gerenciado existente, retorno exclusivo de flags booleanas.
Nao le valores dos campos, nao submete login nem contorna desafios.
Distingue aba conectada, evidencia DOM de login e coletor pronto.
Nao representa garantia de que a sessao remota nao expire depois da
leitura. Erros ou dados ausentes nao equivalem a autenticacao.

Runtime: aplicar somente o patch especifico aos dois modulos originais,
adicionar toa_session_status.py e executar os testes focados. Preservar
as regras adicionais de escopo/identidade do runtime. A candidata local
passou 4 testes (incluindo o teste de captura ja existente) e o probe
real retornou conectado/autenticado/pronto, sem consulta mutante.
A main recebeu candidata equivalente e 7 testes focados passaram.
Nao reiniciar backend nem gateway nesta etapa. O controle de
desconexao usa connected/authenticated; validar comportamento durante
timeout/busy antes de promover. A correcao do indicador nao esta ativa.
O TOA local voltou a responder apos o login do operador.

Worker Cloudflare versao 8 ja publicado e verificado, credenciais
preservadas. Modo cloud da extensao desativado; Datalake antigo sem
receptor ativo confirmado. Nenhum novo fluxo habilitado por inferencia.

## Segunda validacao: transientes e lock do gateway

O probe trata pagina em carregamento/titulo desconhecido como nao
verificada, nao como logout positivo. Uma falha transitoria recebe
uma retentativa curta; login visivel nao e retentado. Falha persistente
nao produz falso autenticado. No runtime gerenciado, a verificacao usa
conexao CDP independente a sessao ja supervisionada, sem esperar o
lock HTTP de consulta/exportacao. Nao abre navegador nem le valores
de campos. 10 testes focados na arvore versionada e 7 no runtime
passaram; probe real confirmou autenticacao, coletor pronto e sem
ocupacao, em 63 ms. Seis cenarios DOM sinteticos conferidos.

Coleta ativa: TOA_BUCKET_COLLECTOR do backend legado; status enabled,
lotes DESC completos e ciclos automaticos habilitados. O iniciador
do monitor separado sistematoa recusa a porta 9341 ocupada pelo
gateway (protege contra Chromes duplicados); porta 8766 do receptor
antigo nao esta aberta. N8n/Firebase permanecem sem alteracao.
Nao iniciar outro coletor nem copiar o schema do Datalake por inferencia.
O deploy local do indicador depende de uma reinicializacao planejada:
importacao agendada 09:00 e ciclos automaticos de 30s estavam habilitados.
Preservar operacao atual durante essa janela.

## Instalacao dos arquivos no runtime

PR #97 incorporado na main: c04d8875ef61258e41b95c236ec31f5c6eec94fc.
Segundo gate integral aprovado. Patch reproduzido sobre os arquivos de origem.
Arquivos toa_session_status.py, test_toa_session_status.py, toa_session_gateway.py
 e toa_secondary_session.py instalados com hashes conferidos e backup em
C:/DominiumRuntime/TOASessionStatusBackup-20261204. Sete testes executados
na pasta do runtime apos a instalacao e probe real autenticado/pronto em 62 ms.
Os processos 8765 e 9341 permaneceram nos PIDs anteriores. A API ativa
continua sem authentication_verified (codigo ainda carregado da versao anterior).
A importacao agendada das 09:00 estava running=true ao fim da verificacao;
nenhum processo reiniciado. Ativacao da correcao aguarda reinicio controlado
fora da importacao/lotes, com verificacao de authentication_verified depois.

## Ativacao operacional 04/12/2026, apos a importacao das 09h

Importacao terminou 09:12:06, proxima janela 11:00. Cinco rotas parciais
(FTZ-DMV_01, FTZ-DMV_01_VT, JCR-DMV_ADM, NTL-DMV e PWM-DMV_VT),
24 OS nao importadas nessas rotas; 19 assinaladas em retry_os_numbers.
Nao repetir automaticamente: requires_human verdadeiro. Nenhuma nova
importacao ou baixa manual foi disparada nesta etapa.

Coleta 09:22:15-09:22:44 terminou com sucesso (5 rotas). Antes de
reiniciar, verificados importacao, automacao, lotes, nightly e collector
ociosos; health-check adquiriu e liberou gate. Confirmada janela com
253s ate ciclo automatico, 142.9s ate proxima coleta. Ctrl-C gracioso
somente no console exclusivo do backend PID 1472, gateway 9341 preservado.
Reiniciado com mesmos argumentos --port 8765 --panel-only; PID 6776.
API retornou authentication_verified=true, authenticated=true,
collector_ready=true, connected=true, busy=false. Opt-ins de importacao,
automatizacao e coleta, e todas as cinco flags operacionais iguais.
Pos-restart: consultas somente leitura 4321376 (2 OS, 0 itens, 500ms)
e 4321295 (2 OS, 10 itens, 9 materiais, 547ms), AID exato, validacao true.
412878646 bloqueado multiple_toa_activities (250ms), sem escolher OS.
Worker /health 200. Auto-improd thread_alive=true, degraded=false;
DESC batch completed 66/66. Indicador corrigido efetivamente ativo.
Backup original C:/DominiumRuntime/TOASessionStatusBackup-20261204.
Datalake antigo/Cloud mode permanecem inativos; sem migracao ou
alteracao Firebase/n8n, nenhuma fila autenticada Cloud homologada.

## Incidente Atlas apos recarga da extensao compartilhada

04/12/2026 09:27: aba NetHome existente e autenticada, extensao 2.6.14
registrada, mas BRIDGE_GET_HEALTH retornava Extension context invalidated.
Causa: aba Atlas conservou contexto anterior apos recarga da extensao
compartilhada durante a homologacao TOA. Nao foi falha de existencia
ou localizacao do equipamento nem do restart Python.
Recuperacao: reload_existing_atlas_tab.js (exatamente uma aba NetHome),
sem recarregar TOA, reiniciar Bot, criar Chrome ou alterar login.
Diagnostico apos reload: bridge health 200, extension-status online,
ageMs=399. Consulta real somente leitura via fila existente para o serial
informado pelo operador: resultado ready/ok, serial e contrato presentes,
4016 ms. Nenhuma mensagem enviada ao WhatsApp, nenhum movimento de estoque.
Para futuras recargas da extensao compartilhada, verificar TODOS os contextos
TOA e Atlas, e recuperar somente a aba afetada apos verificar consultas em
curso. A recarga manual recuperou este incidente; nao foi implantada uma
rotina de recuperacao automatica nesta etapa.
