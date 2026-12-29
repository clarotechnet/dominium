# Estado atual e continuidade — 29/12/2026

**Leitura obrigatoria para outra conta/modelo:** [SYSTEM_HANDOFF_20261229.md](SYSTEM_HANDOFF_20261229.md). Este e o resumo de arquitetura, regras, migracao API, situacao operacional e pendencias do DOMINIUM e Samuel. As secoes abaixo preservam historico; nao usar notas antigas como prova de gate, versao ou estado atual.

- Quatro cidades: Natal/Parnamirim, Fortaleza, Mossoro, Recife. Adesao opera API oficial Imperium com reconfirmacao por IdOS e o TOA por sessao web autenticada; a latencia da conclusao de campo depende da coleta. Cadencia e confirmacao otimizadas, regras de identidade e estoque preservadas.
- StockGuard, tecnico e streaming, importacao com simulacao e bloqueio de divergencia cidade/UF, relatorios e parcial oficial-first com contingencia de leitura. Comissao e relatorio nativos ainda hibridos; 19 campos da listagem, comissoes detalhadas e reversa/miscelaneas pendentes do fornecedor.
- Samuel: diagnostico Baileys evidenciou socket aberto, processo PM2 ativo; ponte do painel reportou desconectada. Investigar separadamente. Otimizar memoria e retencao de logs mediante medicao.
- Codigo servido e checkout Git divergem; bot possui arvore propria. Primeiro obter acesso autorizado ao runtime e auditoria operacional privada; nao restaurar/atualizar de forma cega. Nenhum dado privado, sessao, credencial ou evidencias de clientes no Git.
- Auditoria de leitura, sem iniciar baixa, importacao, transferencia, mensagem WhatsApp ou reinicio. Continuar por prioridades do handoff, testar antes de mudar producao. Atualizar esta memoria com fatos e resultados verificaveis.

---

## 04/12/2026 - Diagnostico importacao parcial

19 OS nao confirmadas, 5 servicos nao encontrados, 23 OS
preexistentes com sincronizacao de instalador incerta.
Readback de tres bases confirma 23 presencas e 24 ausencias
na lista de hoje. Sem reenvio. Candidata corrige last_run apos
restart e exibicao/contagens de tratativa sem alterar escrita.
Veja ../TOA_IMPORT_DIAGNOSTICS_20261204.md.

## 04/12/2026 - Recuperacao automatica Atlas ativa

Contexto invalido da extensao compartilhada recuperado via reload
somente do NetHome; consulta real ok em 4,02s. Watchdog existente
a cada 5min agora verifica erro especifico em dois probes, heartbeat
stale, aba unica e ausencia de acao pendente; cooldown 15min.
10 testes simulados e tarefa real codigo 0, healthy sem reload.
Backup e patch documentados em ../ATLAS_CONTEXT_RECOVERY_20261204.md.
TOA autenticacao verificada ativa, motor automatico saudavel.
Cloud/Datalake e importacao parcial continuam pendencias distintas.

## 04/12/2026 - PR 97 reforcado antes de promover

Probe de sessao com uma retentativa para indisponibilidade transitoria;
sem usar login anterior como evidencia. Runtime gerenciado usa CDP
independente do lock HTTP do gateway. 10 testes repo, 7 runtime,
6 cenarios DOM; probe real 63 ms. Sem restart da operacao (ciclos
automaticos habilitados e importacao 09:00). Monitor sistematoa
inativo; launcher protege porta 9341, receptor 8766 ausente.
Coleta operacional TOA_BUCKET_COLLECTOR preservada. Datalake novo
na main nao corresponde ao monitor antigo; nao implantar duplicado.
Veja ../TOA_SESSION_STATUS_20261204.md.

## 04/12/2026 - Worker publicado e sessao local recuperada

Worker TOA versao 8 publicado a 100%, mesmo D1/secrets, health 200,
rotas privadas sem token 401; evidencias em
../TOA_INTEGRITY_PENDENCIES_20261204.md. Modo cloud desativado no coletor
ativo; transporte local em uso. Nao confundir Worker publicado com
fila autenticada homologada. Datalake antigo segue sem receptor ativo
confirmado. Apos login manual do operador duas consultas locais
passaram, terceira bloqueada por multiple_toa_activities.
Candidata de correcao do indicador de sessao separa aba aberta e
evidencia de login; 4 testes runtime e 7 na main passaram, probe real
ok. Nao aplicada/reiniciada; validar timeouts e controle de desconexao
antes de ativar. Ver ../TOA_SESSION_STATUS_20261204.md.

## 04/12/2026 - Pendencias integridade TOA

Sete testes da extensao ativa 2.6.14 passam apos corrigir somente
test-location-route-parser.js e test-cloud-bridge.js. Backup e
patch reproduzivel verificados. Sem reload ou mudanca no JS ativo.
Worker /health 200 e Wrangler dry-run aprovado; listagem autenticada
retorna 10007, apenas uma conta autorizada disponivel, deploy bloqueado.
API Docker/PostgreSQL 8780 saudavel mas zero snapshots; n8n ativo
publica TOA em Firebase, nao no receptor PostgreSQL antigo.
Backend legado 8765 sem endpoints do novo Datalake. Preservar
arquitetura, nao iniciar receptor duplicado nem reativar fluxo antigo.
Detalhes e reproducao: ../TOA_INTEGRITY_PENDENCIES_20261204.md.

## 03/12/2026 - Integridade TOA homologada na extensao ativa

Extensao 2.6.14 (diferente da 2.6.3 versionada) recebeu apenas dois
JS, com backup e hashes conferidos. Marker toa-integrity-20261203;
arvore 378 nos, sessao autenticada. Tres consultas reais somente leitura
com 2/2/1 OS, inventarios 0/10/4 e materiais 0/9/3 mantidos antes e
depois, AID exato, sem erros. Estoque de recurso sem AID permanece
contexto ignorado; movimento sem AID bloqueia. Campos de troca e
metadados nao observados nas tres respostas. Nao houve baixa real.
Teste parser localizacao preexistente falha na origem e na candidata;
outros testes focados passaram. Worker health 200, listagem autenticada
das versoes Cloudflare falhou; nenhum deploy desse Worker. Backend
8765 nao expoe datalake/connector novo; nao copiar por inferencia.
Reproducao/rollback: ../TOA_INTEGRITY_HOMOLOGATION_20261203.md.

## 03/12/2026 - Auditoria de integridade TOA (staging)

Correcao candidata em checkout isolado da main 850c9e1: normalizador
restringe inventario ao AID exato; PID/login devem concordar nas fontes
diretas e no cache; ponte rejeita listas acima dos limites em vez de truncar;
preserva evidencia de AID/PID/ponto e referencia opcional de troca somente
para auditoria; observa metadados de atributos localmente sem remapear campos.
A ponte encerra resultados acima do limite como falha nao retentavel. Datalake distingue parciais, recusa detalhes antigos e
conflitos de escopo, preserva campos conhecidos e reconcilia o espelho
somente quando o coletor declara snapshot integral validado. Indices por
contrato adicionados. Teste antigo reproduziu 5 itens em vez de 4 e passa
apos a correcao. Testes focados 64 Python (18 skip), 10 testes da ponte e
dois scripts JS passaram. Primeiro gate integral: 1183 Python (21 skip),
26 Python complementares, JS, Ruff e build aprovados; ultimas protecoes
verificadas em JS e aguardam gate integrado com a main atualizada. Sem instalacao, baixa real, mudanca de gates ou
validacao de campo novo na instancia brasileira. API oficial depende de
permissoes concedidas; nao importar mapeamentos de outras operadoras.

## 18/11/2026 — Vistoria diária de materiais em preparação

Coleta de saldos do Imperium por técnico/local, cidade e data no banco
`StockAnalysisData/technician-stock.sqlite3` do servidor. A referência do saldo
da empresa é a importação do Estoque Diário (SAP) da mesma data. Vistoria piloto
em Natal, com consumo acumulado por código, saldos salvos de dois dias e
indicação explícita de dados ausentes. Coleta real de 18/11 concluída em Natal,
180 locais e 18.784 linhas. Consulta de 17/11 confirmou que a origem fornece data
de inclusão de miscelânea, código e técnico. A aplicação web ainda depende da
publicação coordenada do relay, Worker e Hostinger.

## 17/11/2026 — Credencial dos relatórios corrigida

OS e Comissão usavam a credencial DPAPI do checkout legado, ilegível pelo
Windows. O padrão compartilhado agora acompanha o runtime Imperium ativo
e sua configuração de ambiente. Downloads das quatro cidades voltaram
com HTTP 200; bruto/tratado de Mossoró conferidos; TOA responde 200.
Detalhes: [REPORT_CREDENTIAL_REPAIR_20261117.md](../REPORT_CREDENTIAL_REPAIR_20261117.md).

## 11/11/2026 — Relatórios nativos de OS

Implementada a aba Operação > Relatórios de OS: dois XLSX Imperium (Todos e Manutenção / Visita Técnica), período, cidade selecionada, 42 colunas originais. Consulta privada autenticada e somente leitura; preserva status e precisão dos identificadores longos. Natal 10/11 conferido: 889/80 OS. Detalhes e limites em [ORDER_REPORTS_20261111.md](../ORDER_REPORTS_20261111.md).

## Estado vigente — 29/10/2026: DESC por contrato, Adesão e exceção 106

Backup indicado pelo operador `F:\Dominium\Backups\DominiumBackups\KNOWN_GOOD_20261006_155652`
auditado somente por leitura: 13 hashes válidos; contém núcleo DataSnap antigo,
mas não BotDMV/runner de grupos. Métodos centrais de baixa são estruturalmente
iguais aos instalados e ainda exigem equipamentos no 430; não resolvem a baixa
sem itens das acompanhantes. O snapshot já guardava produtivas desligadas.
Confirmado também `execution_enabled=false` no Bot, antes da consulta/fila do
piloto; consultas TEL/ATLAS e `!idid` não comprovam baixa automática. Sem restore
nem mudança de gates. Detalhes na investigação complementar do documento abaixo.

**Exceção autorizada pelo usuário: lote diário 106 às 23h de Brasília ATIVADO**
nas quatro cidades, somente desconexão/retirada em campo no dia, DataSnap,
sem itens. Agendador nativo ativo, configuração relida após reinício.
Prévia real após recarga: Natal 67, Fortaleza 54, Mossoró 10, Recife 141,
sem erros e zero baixas. Os totais serão relidos na janela noturna.
Executor geral, produtivas gerais, WhatsApp automático e execução direta
por grupos permanecem desligados. Não confundir o lote noturno com liberação geral.

Reanalisados três ZIPs da API e quatro grupos DESC. Parser corrigido para
contratos de 7–9 dígitos (inclui Recife), códigos explícitos e mensagens com
agenda/endereço. Vários contratos ou compactos ambíguos bloqueiam; FR não
inventa código. Alocação preserva equipamentos TOA+CSV em um único dono por
código, sem perdas/duplicação; execução multiOS segue bloqueada até homologar
fechamento sem itens das acompanhantes. Adesão oficial bloqueia falta de
qualquer material antes de transferência e rejeita itens em assinatura/GPON.

Instalados oito arquivos com backup e hashes conferidos; serviço 8765 e
Bot PM2 recarregados. Chrome e árvore DominiumMain preservados. Nenhuma
baixa real nem transferência de estoque neste trabalho. Staging: 76 Python
+9 Node aprovados; gate: 982 Python/22 ignorados +14 agendador +12 inbox,
JavaScript, Ruff e build aprovados. A execução noturna ainda deve ser
conferida após 23h; Adesão integral e DESC multiOS ainda não homologadas.

Consultas reais de contratos dos grupos em Mossoró e Recife responderam
HTTP 200 com atividade correta concluída; sem baixa. A leitura genérica não
expôs bucket e não homologa o executor completo por grupos.

Detalhes, caminhos, evidências e limites:
[DESC_ADESAO_REVALIDACAO_20261029.md](DESC_ADESAO_REVALIDACAO_20261029.md).

## Histórico abaixo — aplicar as decisões vigentes acima

## Atualização vigente — 29/10/2026: evidências da API oficial para ADESÃO

Três conversas históricas (Jader/Imperium, Integração Imperium x Technet,
Synia+Technet) e especificação PDF foram analisadas sem versionar dados privados.
Memória curada: [ADESAO_IMPERIUM_EVIDENCIAS_20261029.md](ADESAO_IMPERIUM_EVIDENCIAS_20261029.md).
Tarefa de implementação: https://github.com/clarotechnet/dominium/issues/28

**Regras vigentes:** bucket NTL-DMV é ADESÃO; NTL-DMV_ADM/PWM-DMV_ADM são
DESC. DESC/DataSnap só por grupo/técnico/bucket autorizado; sem miscelâneas;
equipamentos concentrados em uma O.S. por código. ADESÃO/API oficial:
equipamentos e miscelâneas reais; quando faltar material no técnico,
consultar retorno e complementar somente com saldo/origem confirmados.
INST GPON - INST CABO e ASSINATURA: código de baixa sem itens.

**Evidências Jader:** POST /technet/ordemservico HTTP 200 confirma recebimento
na fila, NÃO baixa concluída. Conferir callback e Imperium; número+data
importada do TOA; código do material exato no estoque do instalador; erro
SQL de subconsulta múltipla pode ocorrer por unidades de negócio duplicadas.
PDF descreve endpoints *solicitados*, não entregas verificadas.

**Produção/pendências:** executor geral que causou baixa indevida de ADESÃO
permanece desativado, incluindo produtivo e lote 106. Regras DESC corrigidas
em código local, mas ainda não validadas como fluxo end-to-end ativo.
Falta baixa das outras O.S. sem repetir movimentações, complemento por retorno
na API oficial e testes homologados. Não reativar robô geral.
Antes de qualquer mudança, conferir estado real na implantação e registrar
novas evidências usando AGENTS.md e scripts/agent_memory.py record.

# Consulta4321376 corrigida no runtime —27/10/2026

Fallback exato PID66627+loginZ657615 na árvoreTime.get, sem ignorar guardas.
Gateway e Worker privadoHTTP200, aid203706151,2tarefas,sem blockers/validation.
Backup+patch cirúrgico somente2JS; extensão/página recarregadas,Chrome preservado.
Matheus/Estoque/QC/Worker/Hostinger intactos. Nenhuma baixa nova.
Gate955Python/22skip,JS/Ruff/build aprovados; auxiliar antigo inventory-core
falha preexistente5vs4. Runtime mantém responsável histórico Rodrigo id72142;
recurso/formulário atualBilly pid66627. Não alterar atribuições por inferência.
Após reload esperar árvore carregar: primeiroteste16nós falhou fechado;
371nós e consultas seguintes200. Ver ../TOA_PROVIDER_TREE_REPAIR_20261027.md.

# Baixa real e trabalho compartilhado —27/10/2026

OS2662320818 confirmed409/HTTP200,1equipinstalado,1removido,9miscelaneas;
confirmada14:59:18. Usuario mostrou conclusao e materiais no Imperium.
Observador legado attributionunverified; sem POST real repetido por este agente.

Matheus trabalha simultaneamente em Estoque/QC: preservar. Worker6afba094
14:56 havia perdido GETinstaller; mergeisolado d522317+somenteGETinstaller
publicado7590af22,21JSWorker/QC aprovados. QC200; installeragoraalcancabackend
400porOSjafechada/foradocache. PastaMatheusintacta. Main96b5abcintegrouambos;
30JSda baseintegradaaprovados, politicaSHAconfere/WorkerigualaposnormalizarCRLF.
Antes de novo deployWorker ler versao atual e preservar alteracoes concorrentes.

Nova busca4321376 falha em identificacao do tecnico na extensao:
toa_provider_nao_encontrado. Falha distinta de transporte/login; dados exatos
desse recurso ainda pendentes. Nenhuma atribuicao, reload de extensao ou baixa.
Detalhes ../PRODUCTIVE_SNAPSHOT_REPAIR_20261027.md.

# Baixa com materiais — snapshot corrigido e publicado27/10/2026

PR22/mainb8bf3e6 corrige mistura de autorizacoes antiga/nova na preparacao TOA.
Busca sincroniza linhas exatas completas; resposta atrasada nao sobrescreve
lista atualizada. Editor preserva equipamentos e9materiais nos testes.
Workerf5170254 restaura GETinstaller:2231965/200. Backend mantem suas guardas.
949Python/22skip,34JSfocados,JS/Ruff/build e3release aprovados. Revisao corrigida.
Actions40553080599 tentativa1 buildcompleto/restart500; tentativa2success com
restart e smokes de producao. Assetpublico20261027-productive-snapshot-1/hash
igual ao testado. Sem reinicio Windows/Chrome nem repeticao de baixa real.
OS2662320829 confirmada409;2662320818 antes bloqueada por stale_snapshot.
Baixa produtiva com materiais/equipamento ainda requer teste operacional.
Ver ../PRODUCTIVE_SNAPSHOT_REPAIR_20261027.md.

# Baixa oficial — publicada em27/10/2026 apos autorizacao

PR21 integrado main858dc6a; Hostinger Actions40548766963success com smokes.
Worker45b3f101 permanece validado por canario seguro400. Arvore publicada igual
a testada; site e API de sessao200. Nenhuma baixa real reenviada.
Validacao do clique autenticado bloqueada por login no navegador de teste.
Baixa produtiva de adesao nao deve ser declarada validada.
Ver ../ORDER_CLOSE_PRIVATE_BRIDGE_20261027.md. Bloqueio de push abaixo superado.

# Baixa oficial — transporte privado, publicacao do site pendente

Worker45b3f101 publicado e canario sem efeito validado400. Middleware Hostinger
pronto no commit2b15c02, mas pushmain rejeitado por revisao automatica.
Main permanece217cc928; preparar PR e aguardar autorizacao reconhecida, sem
contornar via merge/API/deploy direto. Nenhuma baixa real enviada.
949Python/22skip,JS/Ruff/build,25focados e3release passaram.
Detalhes: ../ORDER_CLOSE_PRIVATE_BRIDGE_20261027.md.

# Buscar no TOA — transporte corrigido em 27/10/2026

TOA autenticado confirmado; erro era POST de lookup no quick tunnel antigo sem DNS.
Publicado main07e87954, Worker c1913378; Hostinger Actions40512508841success.
Busca agora usa ponte privada existente, somente POST de leitura com perfil explicito,
admin/controller e CSRF na Hostinger; nenhum endpoint de baixa/connect ampliado.
Real4321295/Natal retornou uma atividade, duas tarefas e nove materiais; sem baixa.
960Python/22skip,23JSfocados,Ruff/build,3release aprovados;anon401/viewer403 reais.
Chrome/serviços Python preservados; rollback Worker df06c864 registrado no servidor.
Clique na UI autenticada ainda não validado: navegador de teste exige login DOMINIUM.
Detalhes e limites: ../TOA_LOOKUP_PRIVATE_BRIDGE_20261027.md.

## Histórico anterior — não revalidado nesta mudança

# Estado vigente — espera visível e aba Atlas recuperada26/10/2026,14:48

UIpublicada56581179: fasewaiting,painelAGUARDANDO RESPOSTA semanimação contínua,
avisopersistente;polling/IDs/guardas mantidos. AssetsQUERY/motion/CSS20261026-4,
Actions40371348485success.36UI/947Python/21skip,JS/Ruff/build aprovados;UIreal
verificouCSSpaused,IDs365/412preservados,exportsbloqueados.

AbaAtlasparouderesponderaCDP;Browsermainrespondia,CPU17%,8GBRAMlivre. UMArecarga
somente daaba recuperouJavaScript econsultaNetTaskreal;Chromeeperfilmantidos.
Apósrecarga276938313complete eattachment_recognizedtrue no pipelinee6170b9:
validoua integraçãoapp4instalada antespendente detimeout. Fonte313manual20084
jávalidadaHTTP200; nãoinseridacomoautomático.

Workerretomouconsultas,mas276935365/276935412permanecemattachment_http_404.
Bancoíntegro27jobs183194linhas;nenhumIDnovo. MetaautomáticaNatalcontinuaaberta.
Detalhes:../ATLAS_QUERY_WAITING_HUD_20261026.md. Não repetir reload/restart
emlaço;tentativarecuperaçãofoiúnica,fundamentadaemtargettravado.

## Histórico anterior — checkpoints abaixo superados

# Estado vigente — app4 corrigido em26/10/2026,14:29 America/Sao_Paulo

Vídeo novo revelou313manual comanexoapp-4. Defeito confirmado:FILE_URL só
aceitavaapp1/2/3 e descartava4antes doGET. Corrigido epublicado/instaladoe6170b9;
947Python/21skip,JS,Ruff,build aprovados, regressõesRED→GREEN. Somentepipeline
alterado, backup íntegro27jobs183194linhas preservadas;Chrome preservado.
Hashpipeline6f12cce2e571194558f69e233647adaa7ca1cfd8ce18da595b21e528d1c5a98a.
UIHostinger2475433/asset20261026-3 permaneceinalterada.

MesmoChrome do servidor baixou manual276938313HTTP200app4,15.746.227bytes,
20.084NATAL,hash7af9e8ecdc3fa9b240ea47ab329a39d6937b2a1f190be19c01511becfa66af17.
Origemmanual,não inserido comoautomático. Nenhum novoID nessa intervenção.
201app1/404,266app2/404 confirmados;198failed. Não afirmar que app4corrige404
nem que troca denavegador era necessária. Detalhes:../ATLAS_APP4_VIDEO_COMPARISON_20261026.md.
Validador instalado aceitaapp4 ehashconfere;reconsultas pósinstalação tiveram
timeoutCDP, não concluir sucesso completo nemloginexpirado. Download200313
foi comprovado antes dainstalação no mesmoChrome.
MetaautomáticaNatal aindaaberta; manterpar276935365/276935412semreenvio.
AcessoDesktopCommander restabelecido pelo usuário; cotaantiga é históricosuperado.

## Histórico anterior — estados abaixo superados por este checkpoint

# Estado vigente — QUERY publicada em26/10/2026,13:58 America/Sao_Paulo

Principal+reserva45s e antecipação porFALHOU publicados/instalados no commit
2475433; Actions40363394318success. Código idêntico àárvore local testadaf0b42e8;
gate945Python/21skip,JS,Ruff,build aprovados. Backup préinstalação íntegro,
25jobs183194linhas preservadas; hashesruntime eJavaScriptprodução conferidos.
Chrome preservado. Detalhes:../ATLAS_QUERY_PAIR45_EXECUTION_20261026.md.

Novo teste pelaUI:principal276935365/reserva276935412; confirmação principal
13:56:11, reserva solicitada13:56:57,46s. Reload retomoumesmosIDs. UI13:58
mostra família aguardandoanexo404,CSV/XLSXbloqueados. Geração automáticaNatal
AINDA NÃO integralmente validada; não declarar metaquatrocidades concluída.
Não gerar novasfilas no acompanhamento; preservar opar e osdados anteriores.

DesktopCommander atingiu cotamensal DEPOIS deinstalar e confirmar hashes/smokes.
Não repetir/reconectar para contornar. Inspeção diretaSQLite/arquivoNovo pendente;
UIautenticada doCloudBrowser ainda disponível. Relatório manual2051ready20145
continua resultado distinto e não comprova sucesso desse novo teste.

## Histórico anterior — checkpoints abaixo foram superados

# Checkpoint — reserva45s implementada localmente; publicação aguardando autorização

Commits locais de9e7d8/2a92de3 implementam principal+reserva45s, confirmação
realprocesso, retomada eguardas. Gate939/21skip e33UI aprovados; revisão
corrigida comregressões. Pushmain foi rejeitado por aprovaçãoautomática;
nenhum runtime/deploy/IDnovo alterado. Pedir autorização explícita parapublicar
namain clarotechnet/dominium e instalarrelay combackup. Não contornar rejeição.
Detalhes: ../ATLAS_QUERY_PAIR45_EXECUTION_20261026.md.

# DOMINIUM — handoff operacional verificado

## Estado vigente — 26/10/2026, 09:53, America/Sao_Paulo

Natal manual276922051 recuperado no pipeline existente, job3926df0c8a924e8fb455cd4be36f06ac,
ready/20.145registros. Servidor baixou200app-3; todos os dados conferidos com
original/SQLite, tabela/recarga e CSV/XLSX navegador íntegros e célula por célula.
Origemmanual registrada, nenhum envio novo. Backup antes da inclusão e correção
de horários reais09:24:50/09:24:58/09:25:15. DB25jobs183194linhasíntegro.

Vídeo51s mostra276922323: amarelo→verde, batch03, início de downloadapp-3.
Página processos.do atualiza20s e também mostra verde no automático081404.
Parâmetros bom2051/ruim081 iguais179/5/0/0/0; não dizer que apenas abrirpopup
evitaerro. Pipeline já esperaCOMPLETO+30s. Código inalterado nesta etapa.

Meta automática quatro cidades ainda aberta: ready manual não comprova criação
automática de Natal. Observação ChatGPT horária ativa, prompt atualizado com
relatório recuperado e casos do vídeo; sem novas gerações. Registro completo
../ATLAS_QUERY_VIDEO_RECOVERY_20261026.md. Não voltar a pedir o primeiro ID
antigo: candidato309404 excluído;2051é caso válido já confirmado no servidor.

## Estado vigente — 26/10/2026, 09:11, America/Sao_Paulo

Usuário conseguiu uma geração manual válida: XLS recebido, parser confirmou
20.150 registros todosNATAL. Primeiro ID não informado; screenshot é do segundo
276921301, com404app-1. Pedir primeiro ID para comparar parâmetro/processador
e download pelo servidor. Não inserir arquivo como relatório de outroID.

Manual anterior276921180 FALHOU no atlasBatch03; log fornecido comprova NPE
DAOFactory.getDAO196→getJDBCDAO→executarQueryRelEquipamento623. Não generalizar
esse erro Java às filas COMPLETO404. Falha não é exclusiva de app-1/app-2.

Defeito conector FALHOU→processing corrigido, testado52PythonQUERY e gate914/
21skip, revisão aprovada; publicado/instaladoceae3fd combackup. Pipelinehash
6b0fd4dd8831d116ada242ec8fbd85cd7368db4ad7bb77b7194d8df6e673c7e5,
somente relay reiniciado, Chrome preservado. Consulta real manual agorafailed.
DB24trabalhos163049linhas íntegro; smokes200. UI e HTTPQUERY seguemc94984b.
AutomaçãoChatGPT horária ativa inclui consulta aos dois manuais conhecidos,
além do par276921081/276921083. Nenhum novo ID gerado após usuário assumir
o teste manual. Registro ../ATLAS_QUERY_MANUAL_COMPARISON_20261026.md.

## Estado vigente — 26/10/2026, 08:58, America/Sao_Paulo

Novo par276921081/276921083 confirmado, ambosattachment_http_404 no worker e
no teste manual do usuário. Banco íntegro24 trabalhos/163.049 linhas; smokes200.
Usuário vai gerar um ID manualmente e informar o número: não criar novas filas;
comparar esse ID quando chegar. Automação ChatGPT Acompanhar QUERY de Natal
ativa(is_enabled=true), horária, restrita ao novo par; worker continua leitura/
download combackoff. Não confundir monitor de sessão com entrega de anexo.
Registro: ../ATLAS_QUERY_USER_WATCH_20261026.md. Meta quatro cidades incompleta.

## Estado vigente — 26/10/2026, 08:56, America/Sao_Paulo

Usuário pediu nova QUERY de Natal e observação; depois solicitou mais dois IDs.
Confirmados276921081/276921083, jobs7b7b7ac2707e4201b88fef8845c1775e e
ec629fb48e714ab38995363920194002. Par adicional ao276920952/276921013
(primeiro cliqueUI e reserva). Novo par via conector existente e lote manual
auditado, backup íntegro e persistência antes dos envios; nenhuma terceira
geração automática no lote. Não reenviar script nem gerar IDs adicionais sem
nova instrução. Principalapp-2 aguardando anexo, reservaem processamento às08:56.

Agora existe automação ChatGPT solicitada: Acompanhar QUERY de Natal, horária,
separada do worker de downloads e watchdog de sessãoPT5M. Observar somente
novo par, avisar mudança relevante/resultado validado/intervenção nova e pausar
após validação. Não repetir aviso404 sem novidade. Ver
../ATLAS_QUERY_USER_WATCH_20261026.md. Meta quatro cidades continua incompleta.

## Estado vigente — 26/10/2026, 08:42, America/Sao_Paulo

Monitor real de sessão implementado/testado/publicado: commit5fa3132,
atlas_query_health.py integrado ao Browser Watchdog existente, PT5M. Consultas
reais ao ID276908572 comprovaram sessão às08:37:33 e na execução automática
08:40:08. Não gera QUERY nem renova SSO/captcha. unknown não é login válido;
anexo anunciado não é relatório disponível. Backup do watchdog preservado.

51 testes Python QUERY e gate completo913/21skip aprovados;6 verificações
Windows e revisão independente concluídas. Banco íntegro20 trabalhos/163.049
linhas; serviço QUERY/frontend seguemc94984b. Três cidades prontas reconferidas
na UI; Natal mantém IDs276908463/276908572,404 e exports bloqueados após recarga.
Nenhuma nova QUERY gerada nesta retomada. Meta quatro cidades segue incompleta.

Evidências: ../ATLAS_SESSION_WATCHDOG_EXECUTION_20261026.md. Pedido técnico
preparado para administrador da origem: ../ATLAS_BATATLAS_NATAL_ESCALATION_20261026.md.
Falta acesso aos logs/armazenamento Atlas/BatAtlas ou atuação de quem administra
a origem. Não repetir filas sem hipótese nova. Nenhuma tarefa ChatGPT criada.

## Estado vigente — 26/10/2026, 00:58, America/Sao_Paulo

Sessão Atlas revalidada por consulta real NetTask. **O bloqueio atual é anexo
404 na origem, não login expirado.** Recuperação pela UI confirmou principal
276908463 e reserva automática 276908572; ambos COMPLETO, respectivamente
atlasBatch02/app-2 e atlasBatch01/app-1. XLS/HTML/ZIP 404 e navegação normal
Chrome 404/text-html confirmados para ambos.

Oito IDs novos de Natal sem documento válido nesta investigação. Ação externa:
Atlas/BatAtlas disponibilizar documentos dos IDs 276908463 e 276908572 ou indicar
geração operacional. Não concluir a meta quatro cidades. Fortaleza 29.529,
Recife 55.749 e Mossoró 892 permanecem com os relatórios aprovados anteriormente.

Banco íntegro: 20 trabalhos,163.049 linhas; smokes QUERY/confront/reports 200.
Runtime continua c94984b, hashes conferidos; sem patch, deploy ou restart nesta
retomada. Formulário não expõe seletor de servidor nem alternativa síncrona de
download. Evidência atual em ../ATLAS_QUERY_VERIFICATION_20261026.md.

## Estado vigente — 26/10/2026, 00:29, America/Sao_Paulo

**Meta não concluída: Natal atual segue sem anexo na origem.** Evidências e
continuidade em `../ATLAS_QUERY_VERIFICATION_20261026.md`.

- Novas QUERYs aprovadas: Fortaleza 276907771/29.529 linhas,
  Recife 276907778/55.749, Mossoró 276907784/892. Fontes, banco, tabela, seis
  downloads CSV/XLSX pelo navegador e retomada após recarga conferidos.
- Natal teve seis IDs novos:276907780/276907783,276907851/276907855,
  276907890/276907939. Os últimos estão COMPLETO em atlasBatch02/app-2 e
  atlasBatch01/app-1, mas XLS/HTML/ZIP retornam 404; navegação normal do Chrome
  autenticado também 404. Necessário Atlas/BatAtlas disponibilizar os anexos.
  Não contar o Natal histórico ready como aprovação de geração atual.
- Implementado/testado/publicado: recuperação explícita e idempotente pela UI,
  mantendo IDs antigos, bloqueio de envio incerto e isolamento entre operadores.
  Commit operacional c94984b, web Actions 40262970942 success, hashes iguais ao
  servidor e produção. Migration/restart só do relay, Chrome preservado.
- 42 Python QUERY + 33 JavaScript passaram; quality gate 904 testes Python,
  21 ignorados, JS/Ruff/build/auditoria aprovados. Banco final íntegro:
  18 trabalhos,163.049 linhas; smokes QUERY/confront/reports autenticados200.
- Watchdog Browser apenas monitora abas. Keepalive 80s apresentou sucessos após
  novo login; isso não garante renovação SSO. Validar por serviço/geração real.
- Nenhuma tarefa contínua ChatGPT criada/verificada. Não confundir worker com
  automação do ChatGPT. Não repetir gerações em laço sem evidência nova; novas
  QUERYs necessárias continuam autorizadas, sem TOA/baixas/estoque/contrato/OS.

## Retomada vigente — 25/10/2026, 23:59, America/Sao_Paulo

Sessão Atlas renovada pelo operador; conector confirmou controles das quatro
cidades e leitura NetTask real. Checkpoint anterior de login bloqueado foi
superado. Watchdog Browser apenas monitora processos/abas, sem renovar SSO;
janela aberta não comprova autenticação.

Nova Fortaleza: principal 276907735 com404/app-1; reserva automática 276907771
ready/app-3, 29.529 linhas. Recife atual 276907778 e Natal atual 276907780
geradas pela interface e em acompanhamento. Validar geração atual Mossoró e
fonte/banco/UI/exportações nas quatro cidades antes de concluir a meta.

Defeito UI confirmado e corrigido com RED/GREEN: botão bloqueava para sempre
uma família concluída sem anexo, embora o backend libere nova geração após
oito horas. Nova elegibilidade conservadora exige todos os IDs confirmados,
estados de anexo, prazo e erro404/não-listado/auth; timeout/envio incerto seguem
bloqueados. Somente clique explícito envia POST. Ver
`../ATLAS_QUERY_RECOVERY_PLAN_20261025.md`. Publicação/validação final pendentes
neste checkpoint; nenhum Chrome reiniciado.

## Checkpoint vigente — 25/10/2026, 23:38, America/Sao_Paulo

**Meta não concluída.** Ver `../ATLAS_QUERY_EXECUTION_20261025.md` para evidências
atuais, hashes, backup e testes. As seções seguintes são histórico.

- O usuário autoriza novas QUERYs Atlas necessárias à solução e aos testes nas
  quatro cidades. Isso substitui a proibição antiga de terceira fila Fortaleza.
  Preservar IDs/idempotência; não executar TOA, baixas nem alterações operacionais
  fora dos relatórios. Não reiniciar Chrome sem necessidade comprovada.
- Servidor online, relay 127.0.0.1:8793; quatro módulos QUERY iguais a main.
  Frontend em produção igual ao código atual; último deploy web confirmado
  permanece 29197dd / Actions 40090652088. Nenhum patch/deploy de runtime novo.
- **Bloqueio atual:** formulário de geração exige autenticação Atlas. NetTask
  não disponibiliza FilasForm. Necessário renovar login no Chrome gerenciado
  já aberto no DESKTOP-K7J3E1N. DOMINIUM autenticado pelo Cloud Browser.
- XLS antigos de Fortaleza 276868465/276868467 continuam404. Consulta atual
  não reconfirma COMPLETO nem sessão válida. Banco registra atlas_auth_required;
  interface mostra aviso, preserva IDs após recarga e desabilita exportação.
- 38 testes Python + 20 JavaScript passaram. Backup atual íntegro. Fontes privadas
  e linhas salvas das três cidades ready foram comparadas integralmente; CSV/XLSX
  equivalentes e íntegros. Isso não comprova geração atual.
- Após renovar login: criar QUERY controlada Fortaleza, registrar ID e validar
  até fonte/banco/tabela/exportações; depois geração atual nas outras três cidades.
  Nenhuma nova fila foi enviada durante o bloqueio. Não foi configurada tarefa
  de acompanhamento nesta execução, nem verificada a automação histórica.

> Revisado em 24/10/2026, 17:46, America/Sao_Paulo. Confirmar novamente o
> ambiente antes de agir. Não registrar credenciais, URLs privadas ou clientes.

## Prioridade atual: QUERY de Fortaleza

Meta do usuário: só concluir com fluxo da QUERY testado e funcional nas quatro cidades, com planilha e exportações válidas.
**Meta ainda pendente.** Não encerrar como corrigida por existir fila COMPLETO.

| Cidade | Fila existente | Estado | Linhas |
| --- | --- | --- | ---: |
| Fortaleza principal | 276868465 | attachment_wait / attachment_http_404 | — |
| Fortaleza reserva | 276868467 | attachment_wait / attachment_http_404 | — |
| Natal | 276868277 | ready | 20.179 |
| Recife | 276861849 | ready | 55.807 |
| Mossoró | 276855582 | ready | 893 |

- As duas filas de Fortaleza terminaram no NetTask, servidor atlasBatch01,
  às 16:58:19 e 16:59:44. XLS/HTML/ZIP anunciados em app-1 retornam 404.
  XLS com o mesmo caminho em app-2/app-3 também 404. Navegação Chrome normal
  e leitura CDP confirmam os dois 404. Falta evidência interna do fornecedor
  para explicar a ausência dos arquivos; não inventar causa de armazenamento.
- Não gerar terceira fila, não reenviar geração, não alterar estoque/O.S. e
  não reiniciar Chrome autenticado. O retry existente consulta os mesmos IDs.
- Natal/Recife/Mossoró foram verificados na interface real, nos arquivos locais
  e nas linhas SQLite. Backend exporta CSV/XLSX equivalentes nas três cidades.
  Downloads Cloud Browser: CSV das três e XLSX de Recife verificados; captura
  dos XLSX de Natal/Mossoró não confirmada no diretório compartilhado.
- Memória detalhada: `docs/agent/ATLAS_QUERY_AUTOMATION.md`. Lá estão testes,
  evidências, horários, hashes de versão e backup. Não repetir geração.
- Meta Work com acompanhamento horário ativo para rever apenas os IDs existentes
  e validar a conclusão quando o anexo estiver disponível. Sem nova evidência,
  preservar o estado e evitar avisos repetidos.

## Ambiente e versão

- Sistema: https://dominium.clarotechnet.com.br; repo clarotechnet/dominium.
- Servidor DESKTOP-K7J3E1N, relay privado 8793,
  `C:\DominiumRuntime\DescRelay-20261010`.
- SQLite operacional: `C:\DominiumRuntime\AtlasQueryData\query_jobs.sqlite3`.
- Três módulos QUERY do servidor coincidem com main `fea43ba` em SHA-256.
- Frontend QUERY servido coincide com main; deploy web Actions 40090652088,
  commit 29197dd, success. fea43ba não altera caminhos de deploy Hostinger.
- Supabase: projeto DOMINIUM ACTIVE_HEALTHY na consulta da sessão. Relatórios
  QUERY ficam em SQLite no servidor; nenhuma alteração Supabase foi necessária.
- Backup SQLite consistente de 17:21:38 íntegro, preservado no servidor. Nenhum
  registro operacional alterado por esta investigação; nenhum deploy de runtime.
- 38 testes Python QUERY + 20 JavaScript passaram. Quality gate completo
  aprovado usando TZ=America/Sao_Paulo. Índices do agente regenerados.

## Contexto permanente

DOMINIUM integra TOA/Oracle Field Service, IMPERIUM/DataSnap, Atlas, estoque,
agenda e DESC/WhatsApp. Código no Git; dados privados e perfis fora do Git.
Consultar Seriais e Pendente atendem Natal/Parnamirim, Fortaleza, Mossoró e
Recife. Confronto em lote é somente leitura; histórico não comprova posse atual.
Não presumir que automações TOA/DESC funcionam apenas pela saúde da QUERY;
esses fluxos não foram retestados nesta sessão.

## Retomada segura

1. Ler este arquivo e ATLAS_QUERY_AUTOMATION.md; executar agent_memory.py brief/search.
2. Descobrir servidor conectado; ler estado dos dois IDs sem expor URLs/linhas.
3. Se continuar404, consultar os mesmos anexos no NetTask e manter o backoff.
4. Se disponível, backup antes de alterar runtime/banco, download válido, parser,
   persistência e exportações. Abrir Recursos → Pendente no Cloud Browser.
5. Corrigir código apenas com defeito reproduzido, teste regressivo e verificação.
6. Atualizar documentação com o que foi implementado, testado e publicado.

## Rechecagem de 24/10/2026, 17:32 (America/Sao_Paulo)

- Servidor online. Consulta autenticada e somente leitura ao NetTask confirmou
  novamente as filas 276868465 e 276868467 como complete, com XLS em app-1.
  Download CDP sem cache retornou HTTP 404 para ambas. Nenhum anexo recuperado.
- SQLite lido em modo somente leitura: ambas permanecem attachment_wait /
  attachment_http_404, sem linhas. O worker havia atualizado os registros
  aproximadamente às 17:30 e 17:31, respectivamente; retry segue ativo.
- Relatórios ready preservados: Natal 20.179, Recife 55.807 e Mossoró 893
  linhas, contadas diretamente em query_rows. O banco continua com 8 trabalhos.
- Implementado/publicado: somente este registro técnico; nenhum patch ou deploy
  operacional. Testado nesta rechecagem: leitura NetTask, download dos dois XLS
  e estados/contagens SQLite. Não foram repetidos testes automatizados nem UI.
- Sem geração, alteração operacional ou reinício do Chrome. Meta pendente;
  preservar acompanhamento enquanto o fornecedor não disponibiliza os anexos.

## Validação adicional de 24/10/2026, 17:43–17:46

- Critério de conclusão reforçado pelo usuário: as QUATRO cidades precisam estar
  testadas e funcionais. Acompanhamento existente atualizado e mantido ativo.
- Cloud Browser autenticado: Natal mostrou fila 276868277, 20.179 registros e
  primeira página. XLSX baixado pelo botão e efetivamente recebido: 1.228.297
  bytes, ZIP íntegro, 20.179 linhas de dados e nenhuma fórmula.
- Mossoró mostrou 893 registros. XLSX baixado pelo botão e recebido: 57.626 bytes,
  ZIP íntegro, 893 linhas e nenhuma fórmula. Isso resolve a pendência anterior
  de captura dos downloads XLSX de Natal/Mossoró no ambiente compartilhado.
- Serviço real de exportação executado em cópia descartável do backup (worker
  desativado): CSV e XLSX HTTP 200 nas três cidades ready, 11 colunas, conteúdos
  idênticos célula por célula; 893/55.807/20.179 linhas. Banco operacional intacto.
- NetTask/Chrome autenticado: os seis anexos anunciados XLS/HTML/ZIP das duas
  filas de Fortaleza continuam404; os dois XLS equivalentes em app-2/app-3
  também 404. Não foi encontrado defeito de código novo.
- Cloud Browser, Fortaleza: principal 276868465 e reserva 276868467, mensagem
  "Fila concluída; aguardando a disponibilidade do anexo", CSV/XLSX desabilitados.
  Ainda sem relatório validado; não encerrar meta nem criar terceira fila.
- Implementado/publicado: somente documentação e critério de acompanhamento.
  Testado: downloads UI, integridade XLSX, exportações do serviço e consultas
  existentes. Nenhum patch de runtime, deploy operacional ou reinício do Chrome.

## Rechecagem de 24/10/2026, 18:36 (America/Sao_Paulo)

- Servidor online. Consulta NetTask autenticada, somente leitura, confirmou as
  filas existentes 276868465 e 276868467 como complete, com XLS anunciado em
  app-1. Download CDP sem cache retornou HTTP 404 para ambos novamente.
- SQLite aberto em modo somente leitura: ambos attachment_wait /
  attachment_http_404, 11 falhas de anexo por fila e nenhuma linha persistida.
  Atualizações recentes do worker e próxima consulta agendada confirmam backoff
  ativo. O banco continua com 8 trabalhos; não houve geração adicional.
- Ready e contagens preservados: Natal 20.179, Recife 55.807 e Mossoró 893.
  Não foram repetidos testes de parser, exportações e UI já aprovados, pois
  nenhum código foi alterado e não surgiu nova falha nessas cidades.
- Implementado/publicado nesta rechecagem: somente este registro técnico.
  Nenhum patch, deploy operacional, alteração de banco ou reinício do Chrome.
  Fortaleza permanece pendente de disponibilidade do anexo; manter acompanhamento.

## Rechecagem de 24/10/2026, 19:31 (America/Sao_Paulo)

- NetTask autenticado confirmou 276868465 e 276868467 como complete; os links
  XLS anunciados em app-1 não mudaram. Download CDP sem cache: HTTP 404 em ambos.
- SQLite somente leitura: attachment_wait / attachment_http_404, zero linhas
  nas duas filas. Principal com 15 tentativas e reserva com 14; timestamps e
  próxima consulta demonstram que o worker continua o retry com backoff.
- Banco preservado com 8 trabalhos. Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado nesta rechecagem: NetTask, download existente, estados e contagens.
  Sem código novo ou falha nas cidades ready, testes já aprovados não repetidos.
- Implementado/publicado: somente documentação; nenhum patch/deploy operacional.
  Meta pendente, acompanhamento mantido; nenhum relatório de Fortaleza obtido.

## Rechecagem de 24/10/2026, 20:44 (America/Sao_Paulo)

- Servidor online. NetTask autenticado: 276868465 e 276868467 complete; links
  XLS em app-1 inalterados. Download CDP sem cache retornou HTTP 404 nos dois.
- SQLite somente leitura: ambas attachment_wait / attachment_http_404,
  19 falhas por fila, zero linhas. Atualizações e próximas consultas indicam
  retry ativo. Permanecem 8 trabalhos, sem nova geração.
- Natal ready/20.179, Recife ready/55.807 e Mossoró ready/893 preservados.
- Testado: consultas dos IDs existentes, tentativa dos dois XLS e contagens.
  Testes previamente aprovados não repetidos; nenhum código alterado.
- Implementado/publicado: somente documentação. Nenhum patch, deploy operacional,
  alteração de banco ou reinício Chrome. Meta pendente; manter acompanhamento.

## Rechecagem de 24/10/2026, 21:04 (America/Sao_Paulo)

- NetTask autenticado: 276868465 e 276868467 complete; links XLS em app-1
  inalterados. Nova tentativa CDP sem cache confirmou HTTP 404 em ambos.
- Worker operacional executou às 21:01:13 e 21:02:40, respectivamente:
  21 falhas de anexo por fila, attachment_wait / attachment_http_404,
  zero linhas. Próximas tentativas previstas às 21:16:09 e 21:17:36.
- Leitura SQLite confirmou 8 trabalhos e ready preservados: Natal 20.179,
  Recife 55.807 e Mossoró 893. Nenhuma geração ou alteração operacional.
- Testado: leitura NetTask, tentativa XLS e estados/contagens. Implementado e
  publicado: somente documentação. Sem patch/deploy ou reinício Chrome.
  Meta pendente; a execução está ativa, mas os anexos continuam indisponíveis.

## Rechecagem de 24/10/2026, 21:37 (America/Sao_Paulo)

- Servidor online. Diagnóstico autenticado somente leitura dos IDs existentes:
  276868465 e 276868467 continuam complete no NetTask. Anexos XLS anunciados
  em app-1; download CDP sem cache retornou HTTP 404 em ambos. Nenhum
  relatório recuperado.
- SQLite aberto explicitamente em mode=ro: ambas attachment_wait /
  attachment_http_404, 23 falhas por fila e zero linhas. Últimas atualizações
  do worker às 21:31:23 e 21:32:49. Permanecem 8 trabalhos.
- Ready preservados por contagem direta em query_rows: Natal 20.179,
  Recife 55.807 e Mossoró 893.
- Testado: consulta NetTask, download dos XLS existentes, estados e contagens.
  Implementado/publicado: somente este registro técnico; nenhum patch/deploy
  operacional. Não foram repetidos testes automatizados e UI sem mudança de
  código ou de disponibilidade. Nenhuma fila gerada, alteração operacional
  ou reinício Chrome. Meta pendente; manter acompanhamento sem aviso repetido.

## Rechecagem de 24/10/2026, 22:46 (America/Sao_Paulo)

- Servidor online. Consulta autenticada somente leitura ao NetTask confirmou
  276868465 e 276868467 como complete. Os XLS continuam anunciados em app-1;
  tentativa CDP sem cache retornou HTTP 404 em ambos. Nenhum arquivo recuperado.
- SQLite mode=ro: principal attachment_wait / attachment_http_404, 28 falhas;
  reserva no mesmo estado, 27 falhas; zero linhas nas duas. Timestamps e próxima
  consulta continuam avançando pelo worker. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado nesta rechecagem: NetTask, download dos dois XLS e estados/contagens.
  Testes automatizados, exportações e UI não repetidos sem alteração de código
  ou disponibilidade. Nenhum defeito novo demonstrado no DOMINIUM.
- Implementado/publicado: somente este registro técnico. Sem patch ou deploy
  operacional. Meta pendente, preservar acompanhamento dos IDs existentes;
  ausência de novidade não exige aviso repetido ao usuário.

## Rechecagem de 24/10/2026, 23:26 (America/Sao_Paulo)

- Servidor online. Consulta autenticada somente leitura ao NetTask: filas
  276868465 e 276868467 permanecem complete; XLS anunciados em app-1.
  Download CDP sem cache confirmou HTTP 404 nos dois. Nenhum anexo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 30 falhas
  por fila e zero linhas. Worker atualizou às 23:16:51 e 23:18:18; próximas
  consultas previstas às 23:31:47 e 23:33:14. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma fila criada, alteração operacional ou reinício Chrome.
- Testado: NetTask, download dos dois XLS e estados/contagens SQLite. Sem
  mudança de código ou disponibilidade, não repetidos parser, exportações e UI.
- Implementado/publicado: somente este registro técnico. Nenhum patch ou deploy
  operacional. Meta pendente, manter acompanhamento dos IDs existentes; sem
  novidade que exija aviso ao usuário.

## Rechecagem de 25/10/2026, 00:30–00:33 (America/Sao_Paulo)

- Servidor online. Leitura direta pelo Chrome autenticado, sem cache, dos
  mesmos XLS anunciados anteriormente: HTTP 404 nas filas 276868465 e
  276868467. Nenhum arquivo recuperado; não houve terceira geração.
- A reconsulta dos IDs no NetTask não pôde confirmar novamente o estado
  COMPLETO nesta execução: o iframe recebeu página "Weblogic Bridge Message",
  sem formulário FilasForm, sem campo de senha nem indicação de login.
  O conector registrou RuntimeError de formulário indisponível. Tratar como
  indisponibilidade a reexaminar; não presumir perda de autenticação nem
  confirmar a causa interna sem evidência adicional.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila e zero linhas. Últimos updated_at observados:
  1792897325.7907596 / 1792897412.358884; next_attachment_check:
  1792898221.4787345 / 1792898308.6661613. Esses horários já haviam passado
  nesta verificação. O log contém avisos de poll indisponível; não afirmar
  que o retry está saudável apenas porque existe uma próxima data no banco.
- Banco preservado com 8 trabalhos; contagens diretas:
  Natal ready/20.179, Recife ready/55.807, Mossoró ready/893.
- Uma sondagem Python HTTPS adicional falhou na verificação da cadeia de
  certificados; não foi desabilitada a validação TLS. O HTTP 404 acima foi
  confirmado separadamente pelo Chrome/CDP, não por essa sondagem.
- Testado: downloads CDP dos dois XLS, disponibilidade do formulário NetTask
  e estados/contagens SQLite. Sem alteração de código, não foram repetidos
  parser, exportações, testes automatizados e UI. Não houve patch/deploy,
  alteração operacional de banco ou reinício do Chrome.
- Implementado/publicado: somente este registro técnico. Meta pendente;
  reexaminar disponibilidade do NetTask e anexos existentes. Preservar
  acompanhamento, sem aviso repetido de 404 nem nova geração.

## Rechecagem de 25/10/2026, 01:52–01:53 (America/Sao_Paulo)

- Servidor online. Os dois XLS existentes de Fortaleza (276868465 e
  276868467) foram consultados diretamente pelo Chrome/CDP autenticado, sem
  cache: ambos retornaram HTTP 404. Nenhum arquivo recuperado.
- Reconsulta somente leitura pelo conector NetTask falhou nos dois IDs:
  RuntimeError de formulário indisponível. Não foi possível reconfirmar
  COMPLETO nesta execução; não atribuir a falha à autenticação sem evidência.
  A indisponibilidade já observada na execução anterior continua pendente.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila e zero linhas. updated_at e next_attachment_check não avançaram em
  relação à verificação de 00:30; não afirmar que o retry está saudável.
- Permanecem 8 trabalhos. Contagens diretas preservadas:
  Natal ready/20.179, Recife ready/55.807, Mossoró ready/893.
- Testado: tentativa dos dois XLS, acesso ao formulário NetTask e
  estados/contagens SQLite. Nenhum patch/deploy operacional, alteração do
  banco, nova geração ou reinício do Chrome. Sem mudança de código ou
  disponibilidade, não repetidos parser, exportações e UI já aprovados.
- Implementado/publicado: somente este registro técnico no GitHub.
  Meta pendente; manter acompanhamento dos mesmos IDs, reexaminar NetTask
  quando a origem voltar e evitar avisos repetidos sem novidade.

## Rechecagem de 25/10/2026, 02:11 (America/Sao_Paulo)

- Servidor online. Os dois XLS existentes de Fortaleza (276868465 e
  276868467) foram consultados pelo Chrome/CDP autenticado, sem cache:
  HTTP 404 em ambos. Nenhum anexo recuperado.
- Reconsulta somente leitura dos mesmos IDs no NetTask voltou a falhar
  com RuntimeError de formulário indisponível. Não foi possível reconfirmar
  COMPLETO, nem demonstrar perda de autenticação. Indisponibilidade da
  origem permanece a reexaminar; não há defeito novo comprovado no DOMINIUM.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas; updated_at e next_attachment_check permanecem
  iguais aos registros das verificações anteriores. Não afirmar retry saudável.
- Permanecem 8 trabalhos. Contagens diretas preservadas:
  Natal ready/20.179, Recife ready/55.807 e Mossoró ready/893.
- Testado: download dos dois XLS, disponibilidade do formulário NetTask,
  estados e contagens SQLite. Sem mudança de código ou disponibilidade,
  não foram repetidos testes automatizados, parser, exportações ou UI.
- Implementado/publicado: somente este registro técnico. Nenhum patch,
  deploy operacional, alteração de banco, fila nova ou reinício do Chrome.
  Meta pendente; preservar acompanhamento dos IDs existentes e reexaminar
  a origem. Sem novidade que exija novo aviso ao usuário.


## Rechecagem de 25/10/2026, 03:02–03:04 (America/Sao_Paulo)

- Servidor online. Consulta direta dos dois XLS existentes de Fortaleza pelo
  Chrome/CDP, sem cache: HTTP 404 em 276868465 e 276868467. Nenhum arquivo
  recuperado. Nenhuma geração adicional.
- Reconsulta somente leitura no NetTask falhou nos dois IDs com RuntimeError
  de formulário indisponível. Não foi possível reconfirmar COMPLETO nesta
  execução; não há evidência nova para atribuir a falha à autenticação.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas. updated_at e next_attachment_check permanecem iguais
  às verificações anteriores; não declarar retry saudável.
- Permanecem 8 trabalhos. Contagens diretas preservadas:
  Natal ready/20.179, Recife ready/55.807 e Mossoró ready/893.
- Testado: disponibilidade do formulário NetTask, download dos dois XLS e
  estados/contagens SQLite. Sem mudança de código ou disponibilidade, testes
  automatizados, parser, exportações e UI já aprovados não foram repetidos.
- Implementado/publicado: somente este registro técnico. Nenhum patch/deploy,
  alteração operacional de banco, fila nova ou reinício do Chrome.
  Meta pendente; manter acompanhamento dos mesmos IDs. A indisponibilidade
  da origem permanece a reexaminar, sem novidade que exija aviso repetido.


## Rechecagem de 25/10/2026, 04:38–04:40 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP sem cache dos XLS existentes
  de Fortaleza 276868465 e 276868467: HTTP 404 em ambos; nenhum anexo obtido.
- Reconsulta dos dois IDs no NetTask falhou com RuntimeError de formulário
  indisponível. Não foi possível reconfirmar COMPLETO. Uma sondagem separada
  do formulário de geração indicou AtlasAuthRequired; isso, isoladamente,
  não comprova a causa da indisponibilidade do NetTask.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas. updated_at e next_attachment_check continuam iguais às
  verificações anteriores; não declarar retry saudável.
- Banco preservado com 8 trabalhos. Natal ready/20.179, Recife ready/55.807
  e Mossoró ready/893, por contagem direta em query_rows.
- Testado: downloads existentes, acesso NetTask e estados/contagens SQLite.
  Nenhuma fila criada, alteração de banco, patch/deploy operacional ou reinício
  Chrome. Sem mudança de código ou disponibilidade, não repetidos parser,
  exportações e UI. Implementado/publicado: somente este registro.
- Meta pendente. Indisponibilidade da origem permanece a reexaminar;
  preservar acompanhamento dos IDs existentes, sem aviso repetido de 404.


## Rechecagem de 25/10/2026, 05:27–05:28 (America/Sao_Paulo)

- Servidor online. Download dos XLS existentes de Fortaleza 276868465 e
  276868467 pelo Chrome/CDP, sem cache: HTTP 404 em ambos. Nenhum arquivo
  recuperado; nenhuma geração adicional.
- Reconsulta somente leitura dos IDs no NetTask falhou com RuntimeError de
  formulário indisponível. Não foi possível reconfirmar COMPLETO nem atribuir
  a falha à autenticação. Indisponibilidade da origem permanece a reexaminar.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas. updated_at e next_attachment_check permanecem iguais às
  verificações anteriores; não declarar retry saudável.
- Permanecem 8 trabalhos; contagens diretas preservadas: Natal ready/20.179,
  Recife ready/55.807 e Mossoró ready/893.
- Testado: acesso NetTask, download dos dois XLS e estados/contagens SQLite.
  Nenhum patch, deploy, alteração operacional de banco ou reinício do Chrome.
  Sem mudança de código ou disponibilidade, não repetidos parser, exportações,
  UI e testes automatizados previamente aprovados.
- Implementado/publicado: somente este registro técnico. Meta pendente;
  preservar acompanhamento dos IDs existentes. Sem novidade que exija aviso.


## Rechecagem de 25/10/2026, 06:21–06:22 (America/Sao_Paulo)

- Servidor online. Consulta somente leitura dos dois IDs existentes pelo
  conector NetTask falhou com RuntimeError de formulário indisponível.
  Não foi possível reconfirmar COMPLETO ou demonstrar perda de autenticação.
- Tentativa direta Chrome/CDP sem cache dos XLS existentes 276868465 e
  276868467: HTTP 404 em ambos. Nenhum arquivo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila e zero linhas. updated_at e next_attachment_check não avançaram;
  não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração de banco ou reinício Chrome.
- Testado: acesso NetTask, downloads existentes e estados/contagens SQLite.
  Nenhum defeito novo demonstrado. Sem alteração de código ou disponibilidade,
  testes automatizados, exportações e UI previamente aprovados não repetidos.
- Implementado/publicado: somente documentação; nenhum patch/deploy operacional.
  Meta pendente. Reexaminar indisponibilidade da origem e mesmos anexos;
  sem novidade que exija aviso repetido ou intervenção comprovadamente necessária.


## Rechecagem de 25/10/2026, 07:12–07:13 (America/Sao_Paulo)

- Servidor online. Downloads Chrome/CDP sem cache dos XLS existentes de
  Fortaleza 276868465 e 276868467: HTTP 404 em ambos. Nenhum anexo obtido.
- Reconsulta somente leitura no NetTask falhou nos dois IDs com RuntimeError
  de formulário indisponível. Não foi possível reconfirmar COMPLETO nem
  demonstrar que autenticação é a causa; indisponibilidade permanece pendente.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas; updated_at e next_attachment_check continuam inalterados.
  Não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma fila gerada, alteração operacional de banco
  ou reinício Chrome. Nenhum defeito novo demonstrado no DOMINIUM.
- Testado: acesso NetTask, downloads existentes e estados/contagens SQLite.
  Sem mudança de código ou disponibilidade, não repetidos testes automatizados,
  parser, UI e exportações já aprovados. Implementado/publicado: somente este
  registro técnico; nenhum patch ou deploy operacional.
- Meta pendente; manter acompanhamento dos IDs existentes e reexaminar a origem.
  Nenhuma novidade que exija aviso repetido ou intervenção comprovada.


## Rechecagem de 25/10/2026, 08:31–08:32 (America/Sao_Paulo)

- Servidor online. Downloads diretos Chrome/CDP sem cache dos XLS existentes
  276868465 e 276868467: HTTP 404 em ambos, nenhum anexo recuperado.
- Reconsulta somente leitura pelo conector NetTask falhou nos dois IDs:
  RuntimeError de formulário não carregado no navegador existente. Não foi
  possível reconfirmar COMPLETO nem identificar autenticação como causa.
- SQLite mode=ro: ambos attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas. updated_at e next_attachment_check inalterados;
  não declarar o retry saudável. Banco preservado com 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração adicional, alteração de banco,
  patch/deploy operacional ou reinício do Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem mudança de código ou disponibilidade, testes automatizados, parser,
  UI e exportações já aprovados não repetidos. Implementado/publicado:
  somente este registro técnico.
- Meta pendente; reexaminar disponibilidade da origem e mesmos anexos.
  Sem novidade que exija aviso repetido. A autorização posterior do usuário
  para novas gerações consta no histórico, mas esta verificação agendada
  permaneceu restrita às duas filas existentes conforme seu escopo.


## Rechecagem de 25/10/2026, 09:08–09:09 (America/Sao_Paulo)

- Servidor online. Downloads diretos Chrome/CDP sem cache dos XLS existentes
  de Fortaleza 276868465 e 276868467: HTTP 404 em ambos; nenhum anexo obtido.
- Reconsulta somente leitura no NetTask falhou para os dois IDs com
  RuntimeError de formulário não carregado no navegador existente. Não foi
  possível reconfirmar COMPLETO ou determinar autenticação como causa.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila e zero linhas. updated_at e next_attachment_check permanecem
  inalterados; não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem mudança de código ou disponibilidade, não repetidos parser, exportações,
  UI ou testes automatizados já aprovados. Nenhum defeito novo demonstrado.
- Implementado/publicado: somente este registro técnico; nenhum patch/deploy
  operacional. Meta pendente; reexaminar indisponibilidade da origem e mesmos
  anexos. Sem novidade que exija aviso repetido ou intervenção comprovada.


## Rechecagem de 25/10/2026, 10:30–10:32 (America/Sao_Paulo)

- Servidor online. Downloads diretos Chrome/CDP sem cache dos XLS existentes
  276868465 e 276868467: HTTP 404 em ambos, nenhum anexo recuperado.
- Reconsulta somente leitura no NetTask falhou nos dois IDs com RuntimeError
  de formulário indisponível. Não foi possível reconfirmar COMPLETO nem
  identificar autenticação como causa. Indisponibilidade da origem a reexaminar.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas. updated_at e next_attachment_check permanecem inalterados;
  não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem mudança de código ou disponibilidade, não repetidos parser, exportações,
  UI ou testes automatizados já aprovados. Nenhum defeito novo demonstrado.
- Implementado/publicado: somente este registro técnico; nenhum patch/deploy
  operacional. Meta pendente; preservar acompanhamento dos IDs existentes.
  Sem novidade que exija aviso repetido ou intervenção comprovada.


## Rechecagem de 25/10/2026, 11:53–11:54 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP sem cache dos XLS existentes
  de Fortaleza 276868465 e 276868467 confirmou HTTP 404 em ambos.
  Nenhum anexo recuperado. Reconsulta somente leitura no NetTask falhou
  nos dois IDs com RuntimeError de formulário indisponível; não foi possível
  reconfirmar COMPLETO nem atribuir a indisponibilidade à autenticação.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila e zero linhas. updated_at e next_attachment_check inalterados;
  não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem alteração de código ou disponibilidade, não repetidos testes automatizados,
  parser, exportações ou UI previamente aprovados. Nenhum defeito novo demonstrado.
- Implementado/publicado: somente este registro técnico; nenhum patch/deploy
  operacional. Meta pendente; reexaminar disponibilidade da origem e anexos
  existentes. Sem novidade que exija aviso repetido ou intervenção comprovada.


## Rechecagem de 25/10/2026, 13:56 (America/Sao_Paulo)

- Servidor online. Consulta direta dos XLS existentes de Fortaleza pelo
  Chrome/CDP, com credenciais da sessão e cache desabilitado: HTTP 404
  nas filas 276868465 e 276868467. Nenhum arquivo recuperado.
- SQLite aberto em mode=ro: ambas attachment_wait / attachment_http_404,
  33 falhas por fila; updated_at e next_attachment_check continuam iguais
  aos registros anteriores. Não declarar retry saudável.
- Contagem direta em query_rows preservada: Natal ready/20.179,
  Recife ready/55.807 e Mossoró ready/893. Permanecem 8 trabalhos.
- A tentativa de reconsulta NetTask desta execução não produziu resultado
  recuperável da sessão de processo remoto; não reconfirmar COMPLETO
  nem atribuir causa à autenticação com base nesta execução.
- Testado: downloads CDP dos dois XLS e estados/contagens SQLite.
  Implementado/publicado: somente este registro técnico; nenhum patch
  ou deploy operacional. Sem alteração de banco, geração de fila ou
  reinício Chrome. Parser, exportações e UI não repetidos sem novo anexo.
- Meta pendente. Indisponibilidade dos anexos permanece; manter acompanhamento
  dos IDs existentes sem aviso repetido de HTTP 404.


## Rechecagem de 25/10/2026, a partir de 14:11 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP dos XLS existentes das filas
  276868465 e 276868467, com cache desabilitado e credenciais da sessão:
  HTTP 404 em ambos. Nenhum arquivo recuperado.
- Consulta somente leitura dos dois IDs via evaluate_query falhou:
  RuntimeError de formulário não carregado no navegador existente.
  Não foi possível reconfirmar COMPLETO ou atribuir a causa à autenticação.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas. updated_at e next_attachment_check permanecem
  inalterados; não declarar retry saudável.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem novo anexo ou alteração de código, parser, exportações, interface e
  testes automatizados não repetidos. Nenhum defeito novo demonstrado.
- Implementado/publicado: somente registro técnico; nenhum patch ou deploy.
  Meta pendente; indisponibilidade da origem permanece a reexaminar.
  Sem novidade que exija aviso repetido. Esta execução ficou restrita às
  duas filas existentes; não interferiu com trabalho interativo posterior.


## Rechecagem de 25/10/2026, 15:25–15:27 (America/Sao_Paulo)

- Servidor online. Downloads Chrome/CDP com cache desabilitado e credenciais
  da sessão dos XLS existentes 276868465 e 276868467: HTTP 404 em ambos.
  Nenhum arquivo recuperado. Consulta somente leitura pelo conector NetTask
  falhou nos dois IDs com RuntimeError de formulário indisponível; não foi
  possível reconfirmar COMPLETO nem determinar autenticação como causa.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas. updated_at e next_attachment_check inalterados;
  não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem novo anexo ou mudança de código, não repetidos parser, exportações,
  interface e testes automatizados previamente aprovados.
- Implementado/publicado: somente este registro técnico; nenhum patch/deploy.
  Meta pendente; manter acompanhamento dos mesmos IDs e reexaminar a origem.
  Sem novidade que exija aviso repetido ou intervenção comprovada.


## Rechecagem de 25/10/2026, 16:50–16:52 (America/Sao_Paulo)

- Servidor online. Downloads diretos Chrome/CDP dos XLS existentes
  276868465 e 276868467, com cache desabilitado e credenciais da sessão:
  HTTP 404 em ambos. Nenhum anexo recuperado.
- Consulta somente leitura evaluate_query dos dois IDs falhou com
  RuntimeError de formulário não carregado no navegador existente.
  Não foi possível reconfirmar COMPLETO. Sondagem estrutural adicional
  apresentou sinais divergentes (resultado inicial login=true, seguido
  de documento de detalhes sem campo de senha ou aviso de expiração);
  não concluir autenticação como causa sem reprodução isolada.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas; updated_at e next_attachment_check continuam
  inalterados. Não declarar retry saudável. Permanecem 8 trabalhos.
- Natal ready/20.179, Recife ready/55.807 e Mossoró ready/893,
  por contagem direta em query_rows. Relay 8793 responde HTTP 401 ao
  GET anônimo de /api/atlas-query/jobs, conforme proteção esperada.
- Testado: downloads existentes, consulta NetTask, banco somente leitura
  e disponibilidade protegida do relay. Nenhuma geração, alteração
  operacional de banco ou reinício Chrome. Sem novo anexo ou patch,
  parser, exportações, UI e testes automatizados não repetidos.
- Implementado/publicado: somente este registro técnico; nenhum patch
  ou deploy operacional. Meta pendente; preservar acompanhamento dos
  mesmos IDs. Sem novidade conclusiva para notificação repetida.


## Rechecagem de 25/10/2026, a partir de 17:18 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP dos XLS existentes das filas
  276868465 e 276868467, com cache desabilitado e credenciais da sessão:
  HTTP 404 em ambos, success=false. Nenhum anexo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas
  por fila, zero linhas. updated_at e next_attachment_check continuam nos
  valores anteriores; não declarar retry saudável. Permanecem 8 trabalhos.
- Contagem direta preservada: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Tentativas de reconsulta NetTask foram iniciadas, mas suas sessões de
  processo remoto terminaram sem resultado final recuperável. Não confirmar
  COMPLETO nem atribuir causa à autenticação com base nesta execução.
- Testado: downloads existentes e estados/contagens SQLite. Sem novo anexo
  ou alteração de código, parser, exportações, UI e testes automatizados
  previamente aprovados não repetidos. Nenhum defeito novo demonstrado.
- Implementado/publicado: somente este registro técnico; nenhum patch/deploy
  operacional. Meta pendente; preservar acompanhamento dos IDs existentes,
  sem aviso repetido de HTTP 404 ou interferência na investigação interativa.


## Rechecagem de 25/10/2026, 18:25–18:26 (America/Sao_Paulo)

- Servidor online. Downloads diretos Chrome/CDP dos XLS existentes
  276868465 e 276868467, sem cache e com credenciais da sessão:
  HTTP 404 / success=false em ambos. Nenhum anexo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404,
  33 falhas por fila, zero linhas. updated_at e next_attachment_check
  permanecem inalterados; não declarar retry saudável. Banco com 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Reconsulta somente leitura dos dois IDs via evaluate_query iniciada,
  mas a sessão remota terminou sem resultado final recuperável. Não
  reconfirmar COMPLETO nem atribuir causa à autenticação nesta execução.
- Testado: downloads existentes e estados/contagens SQLite. Sem novo
  anexo ou alteração de código, não repetidos parser, exportações, UI
  e testes automatizados previamente aprovados.
- Implementado/publicado: somente registro técnico; nenhum patch/deploy
  operacional. Meta pendente; acompanhamento preservado sem aviso repetido
  de 404 e sem interferir na investigação interativa.


## Rechecagem de 25/10/2026, 19:09–19:14 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP dos XLS existentes das filas
  276868465 e 276868467, sem cache e com credenciais da sessão:
  HTTP 404 / success=false em ambos. Nenhum anexo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404,
  33 falhas por fila e zero linhas. updated_at e next_attachment_check
  permanecem inalterados; não declarar retry saudável. Banco com 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes e estados/contagens SQLite. O estado atual
  COMPLETO no NetTask não foi reconfirmado nesta execução. Sem novo anexo ou
  alteração de código, não repetidos parser, exportações, UI e testes aprovados.
- Implementado/publicado: somente este registro; nenhum patch/deploy operacional.
  Meta pendente; acompanhamento preservado, sem aviso repetido de HTTP 404.


## Rechecagem de 25/10/2026, 20:08–20:10 (America/Sao_Paulo)

- Servidor online. Downloads Chrome/CDP dos XLS existentes 276868465 e
  276868467, sem cache e com credenciais da sessão: HTTP 404 / success=false
  em ambos. Nenhum anexo recuperado.
- Reconsulta somente leitura via evaluate_query falhou nos dois IDs com
  RuntimeError de formulário indisponível. COMPLETO não reconfirmado nesta
  execução; autenticação não demonstrada como causa.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila, zero linhas. updated_at e next_attachment_check inalterados; não
  declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Testado: downloads existentes, acesso NetTask, estados e contagens SQLite.
  Sem novo anexo ou código alterado, parser, exportações, UI e testes já
  aprovados não repetidos. Nenhum defeito novo comprovado no DOMINIUM.
- Implementado/publicado: somente documentação; nenhum patch/deploy operacional.
  Meta pendente; manter acompanhamento dos IDs existentes sem aviso repetido.


## Rechecagem de 25/10/2026, a partir de 21:51 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP dos XLS existentes de Fortaleza
  276868465 e 276868467, com cache desabilitado e credenciais da sessão:
  HTTP 404 / success=false em ambos. Nenhum arquivo recuperado.
- SQLite mode=ro: ambas attachment_wait / attachment_http_404, 33 falhas por
  fila e zero linhas. updated_at e next_attachment_check permanecem inalterados;
  não declarar retry saudável. Permanecem 8 trabalhos.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- A sessão remota da tentativa de consulta NetTask não disponibilizou resultado
  final recuperável. COMPLETO não reconfirmado nesta execução; não atribuir
  causa à autenticação. Downloads foram reconfirmados com saída sanitizada
  temporária para evitar perda do resultado da sessão remota.
- Testado: downloads existentes e estados/contagens SQLite. Sem novo anexo ou
  código alterado, parser, exportações, interface e testes já aprovados não
  repetidos. Nenhum defeito novo demonstrado no DOMINIUM.
- Implementado/publicado: somente documentação; nenhum patch/deploy operacional.
  Meta pendente; manter acompanhamento dos IDs existentes sem aviso repetido.


## Rechecagem de 25/10/2026, 22:20–22:21 (America/Sao_Paulo)

- Servidor online. Download direto Chrome/CDP dos XLS existentes das filas
  276868465 e 276868467, sem cache e com credenciais da sessão:
  HTTP 404 / success=false em ambos. Nenhum arquivo recuperado.
- Consulta somente leitura evaluate_query dos dois IDs retornou RuntimeError.
  COMPLETO não reconfirmado nesta execução; não atribuir causa à autenticação.
- SQLite mode=ro: ambas attachment_wait, zero linhas. Permanecem 8 trabalhos.
  Leitura inicial dos estados confirmou attachment_http_404, 33 falhas por
  fila, updated_at e next_attachment_check inalterados. Não declarar retry saudável.
- Contagens diretas preservadas: Natal ready/20.179, Recife ready/55.807,
  Mossoró ready/893. Nenhuma geração, alteração operacional ou reinício Chrome.
- Resultados da sondagem recuperados integralmente por saída temporária
  sanitizada no servidor, inclusive confirmação final de término; a sessão
  de processo remoto deixou de estar disponível, sem perda das evidências.
- Testado: download dos dois anexos existentes, consulta NetTask e
  estados/contagens SQLite. Sem novo anexo ou mudança de código,
  parser, exportações, UI e testes previamente aprovados não repetidos.
- Implementado/publicado: somente este registro; nenhum patch/deploy operacional.
  Meta pendente; indisponibilidade da origem a reexaminar nos mesmos IDs.
  Sem novidade que justifique aviso repetido ao usuário.
