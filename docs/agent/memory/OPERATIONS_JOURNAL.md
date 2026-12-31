# DOMINIUM — diário de decisões e entregas dos agentes

Cada agente deve registrar **o que mudou, por quê, testes verificados,
status de publicação e próxima pendência**. Use:
`python scripts/agent_memory.py record --title "..." --why "..." --changed "..." --tests "..." --next "..."`.

Não incluir credenciais, dados pessoais de técnicos ou clientes, seriais
reais, contratos, tokens de autenticação ou informações de sessão.


## 2026-10-23 04:41 UTC — Memoria portatil DOMINIUM

**Motivo:** Continuar trabalho entre agentes sem depender da memoria interna

**Alterado:** Indices FTS5 API MCP skills adaptadores Git hooks e handoff ZIP

**Verificação:** Sete testes de memoria aprovados e smoke FTS5 executado

**Próximo passo/pendência:** Quality gate integrado commit push e validacao de CI

## 2026-10-23 13:58 UTC — QUERY_Atlas_Automatica

**Motivo:** Reproduzir_fluxo_do_video

**Alterado:** Fila_Atlas_autenticada_retry_404_tabela_CSV_XLSX

**Verificação:** Quality_gate_ok_relay_antigo_preservado

**Próximo passo/pendência:** Validar_publicacao_e_anexo_404

## 2026-10-23 14:29 UTC — Hostinger_runtime_dependency_guard

**Motivo:** Restaurar_QUERY_Atlas_com_deploy_seguro

**Alterado:** atlas-query-policy_js_incluido_no_pacote_e_testes_de_dependencias

**Verificação:** hostinger_packaged_node_require_OK_quality_gate_OK

**Próximo passo/pendência:** Validar_github_actions_e_site_publico

## 2026-10-24 20:27 UTC — Fortaleza_QUERY_404_verificado_Cloud_Browser_20261024

**Motivo:** Reproduzir a falta da planilha e recuperar os dois IDs existentes sem duplicar filas

**Alterado:** Diagnostico somente leitura: NetTask COMPLETO em atlasBatch01, ambos XLS e demais anexos em app-1 com HTTP404; navegação Chrome normal confirma; outros tres relatorios validos. Memoria e indices atualizados, sem patch/deploy operacional.

**Verificação:** 38 Python QUERY e 20 JavaScript passaram; quality_gate completo com TZ America/Sao_Paulo aprovado; tres fontes reparseadas, backend CSV/XLSX equivalente; CSV tres cidades e XLSX Recife baixados/verificados; backup SQLite integro.

**Próximo passo/pendência:** Preservar filas 276868465 e 276868467; continuar leitura/download pelo retry existente e acompanhamento horario Work; nao gerar terceira fila; concluir somente apos anexo, parser, ready, tabela e exportacao Fortaleza verificados.

## 2026-10-26 02:40 UTC — QUERY Atlas: sessao atual bloqueia geracao nas quatro cidades

**Motivo:** Executar nova validacao autorizada sem repetir a restricao historica de Fortaleza

**Alterado:** Diagnostico atual de servidor e producao; autorizacao de novas QUERYs registrada; sessao Atlas exige login; dois XLS existentes ainda404; nenhum patch operacional

**Verificação:** 38 Python e 20 JavaScript passaram; Fortaleza persiste apos recarga; fontes e banco iguais em tres cidades; CSV/XLSX equivalentes e integros; backup SQLite ok

**Próximo passo/pendência:** Operador renovar login Atlas no Chrome gerenciado do servidor; depois nova geracao Fortaleza e validacao atual nas quatro cidades

## 2026-10-26 03:31 UTC — QUERY Atlas: tres cidades novas validadas; Natal bloqueada na origem; recuperacao publicada

**Motivo:** Retomar apos login renovado e validar geracao atual sem reutilizar relatorio antigo

**Alterado:** a8917e4 e c94984b publicados: botao apos janela de reutilizacao e recuperacao vinculada idempotente; relay migrado com backup sem reiniciar Chrome; dez IDs novos rastreados

**Verificação:** 42 Python QUERY e33 JS; quality gate904 Python21skip aprovado; fonte banco e CSV/XLSX de Fortaleza29529 Recife55749 Mossoro892 identicos; UI recarga e seis downloads integros; smokes200; SQLite18jobs163049rows ok

**Próximo passo/pendência:** Atlas/BatAtlas disponibilizar anexos Natal276907890 e276907939, completos no NetTask mas XLS HTML ZIP404 inclusive navegacao Chrome; depois validar Natal atual e so entao concluir quatro cidades

## 2026-10-26 03:58 UTC — Retomada Atlas autenticado; Natal novos IDs463572 com anexos404

**Motivo:** Continuar execucao apos usuario citar bloqueio antigo de login

**Alterado:** Somente diagnostico e recuperacao explicita na UI: principal276908463 e reserva276908572, NetTask COMPLETO, XLS HTML ZIP404 e navegacao Chrome404; nenhum patch ou restart

**Verificação:** Consulta NetTask real autenticada; formulario quatro cidades; SQLite20jobs163049rows integrityok; smokes QUERYconfrontreports200; runtimec94984b hashes iguais; sem novos testes de codigo inalterado

**Próximo passo/pendência:** AtlasBatAtlas disponibilizar anexos dos IDs276908463 e276908572 em batch02app2 e batch01app1; apos200 validar Natal e concluir quatro cidades

## 2026-10-26 11:42 UTC — Atlas watchdog comprova sessao por NetTask

**Motivo:** Aba Atlas aberta e tarefa exit0 nao comprovam autenticacao; Natal atual tem anexos404

**Alterado:** Monitor somente leitura instalado em tarefa existentePT5M; commit5fa3132; backup preservado; pedido tecnico Atlas/BatAtlas preparado sem envio

**Verificação:** 9 novos RED-GREEN;51 QUERY Python;gate913 com21skip;6 verificacoes Windows;revisao independente;execucoes08:37 e08:40 autenticadas;DB20jobs163049linhas integro;UI3cidades ready eNatal404 persistente apos recarga

**Próximo passo/pendência:** Administrador Atlas/BatAtlas investigar anexos276908463e276908572; depois validar Natal ate CSV-XLSX e recarga. Monitor nao renova SSO. Nenhuma tarefa ChatGPT criada

## 2026-10-26 11:57 UTC — Natal novo par pedido pelo usuario e observacao horaria

**Motivo:** Usuario pediu novos IDs para testar apesar da dificuldade com suporte Atlas

**Alterado:** Confirmados276921081e276921083 em lote explicito auditado; backup antes; conector existente; sem terceiro automatico. Automacao ChatGPT horaria criada para observar par, distinta do worker

**Verificação:** IDs confirmados e salvos; manifestotwo_ids_confirmed;SQLiteintegrityok;principalapp2aguarda anexo e reservaem processamento;sem mudanca de codigo

**Próximo passo/pendência:** Observar somente par novo, conferir anexo e validar fonteDBUIexportacoesrecarga se disponivel; nao gerar mais IDs nem repetir avisos404

## 2026-10-26 12:12 UTC — Natal manual valido e parser FALHOU corrigido

**Motivo:** Arquivo manual valido20150NATAL e log NPE manual180 revelaram falha intermitente; estadoFALHOU era classificado processing

**Alterado:** Pipeline ceae3fd publicado e instalado combackup; apenas relay reiniciado; automacao horaria atualizada com manuais180e301; primeiro ID valido ainda falta

**Verificação:** RegressaoREDprocessing_vs_failed depoisGREEN;52QUERY Python;gate914com21skip;revisao14pipelineOK;consulta real180failed;DB24jobs163049linhasintegridadeok;smokes200anon401;parserXLS20150NATAL

**Próximo passo/pendência:** Obter primeiro ID que entregou XLS, comparar parametros/processador e download/hash servidor; nao gerar outras filas

## 2026-10-26 12:54 UTC — Natal manual2051 recuperado e video comparado

**Motivo:** Usuario comprovou downloadsapp3 e forneceu video amarelo-verde; comparar sem inferir garantia

**Alterado:** Manual2051 recuperado combackup no pipeline;20145linhas ready; datasAtlas corrigidas combackup; automacao horaria diferenciada. Nenhum novo ID nem patch produzido nesta etapa

**Verificação:** OriginalDBtodosdadosiguais;servicoCSV-XLSX200integros;browserCSV-XLSX20145x11todascelulasiguais;reloadID2051;DB25jobs183194linhasok;video51s eGETprocessosverde tambem em081404;parametros2051e081iguais

**Próximo passo/pendência:** Validar geracao automatica atual Natal sem depender de recuperacao manual. Nao gerar novas filas na observacao e nao declarar quatro cidades prontas

## 2026-10-27 17:10 UTC — Baixa oficial: ponte verificada, site aguardando publicacao

**Motivo:** POST de baixa ainda usava quick tunnel sem DNS apesar da busca TOA corrigida

**Alterado:** Middleware dedicado de baixa, Worker e release preparados; Worker 45b3f101 publicado com rollback. Main permanece217cc928 apos rejeicao de aprovacao automatica; preparar PR sem contornar.

**Verificação:** 949 Python/22skip, JS/Ruff/build;25focados e3release; canario sem efeito backend400,anonimo401,viewer403,DataSnap400,cidade duplicada404; nenhuma baixa real

**Próximo passo/pendência:** Obter autorizacao reconhecida para main/deploy do PR; depois validar interface e estado Imperium antes de repetir candidata

## 2026-10-27 17:18 UTC — PR21 publicado com autorizacao explicita

**Motivo:** Usuario autorizou integrar PR21 na main e deploy Hostinger

**Alterado:** Merge858dc6a; Actions40548766963success, smokes de producao e HTTP200; Worker45b3f101 preservado; nenhuma baixa real reenviada

**Verificação:** 25testes focados reconferidos; arvore publicada igual a testada; CI/build/smokes success; canario backend400;anonimo401/viewer403

**Próximo passo/pendência:** Entrar no navegador de teste se necessario e validar clique autenticado; conferir estado Imperium e dados de tecnico/equipamentos/materiais antes da baixa produtiva

## 2026-10-27 17:40 UTC — Snapshot produtivo e consulta de tecnico corrigidos para publicacao

**Motivo:** OS2662320818 bloqueada por hash antigo antes de qualquer escrita; GETinstaller404

**Alterado:** Busca atualiza linhas exatas completas; editor usa autorizacao coerente; resposta atrasada nao sobrescreve lista nova; GETinstaller autorizado; guardas backend preservadas

**Verificação:** 34JSfocados,949Python/22skip,JS/Ruff/build,3release; revisao independente e corrida corrigida RED/GREEN; materiais9+equipamento preservados no prepare/submit real simulado

**Próximo passo/pendência:** Concluir Worker e publicacao site; validar leitura instalador e pedir novo teste operacional sem repetir baixa automaticamente

## 2026-10-27 17:49 UTC — PR22 publicado e validado tecnicamente

**Motivo:** Corrigir stale_snapshot e404 de validacao tecnico mantendo guardas de baixa

**Alterado:** PR22/mainb8bf3e6; Workerf5170254; Actions40553080599 tentativa2success apos restart500na1; assetnovo+hashconfere; GETinstaller200

**Verificação:** 949Python/22skip,34JSfocados,JS/Ruff/build,3release; revisao e guardadecorrida corrigidas; CI+smokes de producao success; nenhuma baixa real repetida

**Próximo passo/pendência:** CtrlF5, nova busca do contrato e revisao da OS2662320818 antes de confirmar; validar resultado no Imperium, nao declarar materiais reais baixados ainda

## 2026-10-27 18:12 UTC — Baixa real confirmada; ponte mesclada preservando Matheus

**Motivo:** Aviso de tecnico404 separado de baixa concluida; publicacao concorrente de Estoque/QC perdeu rota

**Alterado:** Restaurada apenasGETinstaller em copia isolada da base de Matheus; Worker7590af22 comQC preservado; pastaMatheusintacta; main96b5abc ja integra ambos

**Verificação:** Confirmacao409/HTTP200,1instalado1removido9materiais;21JSWorkerQC e30JSmainintegrada;QC200,installeragoraatingebackend400porOSforaCache;POLICYhashconfereWorkerCRLFnormalizado

**Próximo passo/pendência:** Investigar somente identificacao tecnico da busca4321376/TOA_provider_nao_encontrado; nao repetir baixa confirmada; conferir ultima versao compartilhada antes de deploy

## 2026-10-27 18:29 UTC — TOA resource tree fallback restores contract4321376 lookup

**Motivo:** Search/details omitted Provider name although Time.get identifies exact PID66627/loginZ657615

**Alterado:** Added validated tree lookup and regression; surgical runtime patches with hash guards/backups preserve Matheus extras; extension/page reloaded without restarting Chrome

**Verificação:** 955Python22skip JS Ruff build pass; gateway and Worker200 exact aid203706151 two tasks no blockers; unrelated inventory-core auxiliary test remains5vs4

**Próximo passo/pendência:** Publish skip deploy; preserve historical assigned technician vs current route distinction and do not repeat confirmed close2662320818

## 2026-10-29 18:23 UTC — DESC por contrato e correcao de alocacao entre OS

**Motivo:** Mensagens reais dos quatro grupos incluem contratos de nove digitos e varios formatos; equipamento nao pode ser duplicado nem perdido

**Alterado:** Parser regional conservador, caixa de mensagens com nove digitos, dono unico dos equipamentos por codigo, evidencia completa e bloqueio de multiOS sem protocolo homologado

**Verificação:** Nove testes Node e setenta e seis testes Python no staging Windows; quality gate principal aprovado

**Próximo passo/pendência:** Homologar baixa das OS acompanhantes sem movimentacao e validar o fluxo completo de grupos antes de habilitar execucao

## 2026-10-29 18:23 UTC — Adesao com materiais completos e excecao diaria 106 das 23h

**Motivo:** Operador exige todos os itens TOA na Adesao e autorizou manter somente o lote noturno 106 ativo

**Alterado:** Assinatura e GPON somente codigo; qualquer material sem cobertura bloqueia antes de transferencia; lote 106 ativado nas quatro cidades e leituras ocupadas recebem retry limitado

**Verificação:** Quality gate: 982 testes principais com 22 ignorados, mais 14 de agendador e 12 de caixa de mensagens, JavaScript, Ruff e build aprovados; status real do agendador conferido

**Próximo passo/pendência:** Conferir execucao operacional apos 23h e validar transferencia oficial, retorno assincrono e Adesao completa sem reativar o varredor geral

## 2026-10-29 18:57 UTC — Auditoria do backup KNOWN_GOOD de 06/10 e gates DESC

**Motivo:** Operador indicou snapshot antigo para recuperar funcionamento das baixas pelos grupos

**Alterado:** Documentado inventario, integridade e comparacao AST; nenhuma alteracao de codigo ou runtime; Bot e runner continuam desarmados

**Verificação:** 13 hashes SHA-256 conferidos; comparacao AST de cinco metodos centrais; parser reproduzido e consultas TOA/Imperium somente leitura

**Próximo passo/pendência:** Homologar fechamento DESC sem itens das acompanhantes com equipamentos concentrados em uma OS; nao restaurar snapshot como correcao

## 2026-11-04 20:32 UTC — Contrato e sonda somente leitura do relatório Equipamentos Utilizados

**Motivo:** ZIP do fornecedor contém contrato offline mas não pacotes reais ou extrator; providers anteriores foram confundidos com outro fluxo

**Alterado:** Adicionado contrato com dois providers, validações estritas, verificação de versão ClientVCL e probe DataSnap somente connect+prepare; sem rotas, sem deploy

**Verificação:** 8 testes novos + 8 testes existentes aprovados; CLI offline e compilação aprovadas

**Próximo passo/pendência:** Capturar AS_GetRecords sem segredos da versão instalada, homologar payload, conferir saída por OS e código e integrar com seis abas

## 2026-11-04 21:23 UTC — MIDAS BCD legado 18 bytes e captura real de equipamentos utilizados

**Motivo:** ClientVCL de Natal retornou 89 linhas consolidadas e 1142 por OS mas o decodificador MIDAS nao suportava BCD tipo 5

**Alterado:** Corrigida leitura de BCD fixo 18 bytes com Decimal JSON-safe; documentados cabeçalhos obtidos localmente, privacidade da captura e falta de pacote cliente-para-servidor

**Verificação:** 25 testes dirigidos aprovados; dados reais decodificados em memoria no PC de origem; sem transferir PCAP

**Próximo passo/pendência:** Capturar apenas requisicao AS_GetRecords original e validar filtros/IDs; depois implementar consulta de leitura no Dominium

## 2026-11-05 18:12 UTC — Captura original e requests DataSnap byte a byte de Equipamentos Utilizados

**Motivo:** Duas capturas PktMon omitiam cliente-servidor; Wireshark/Npcap comprovou prepare mais duas chamadas execute

**Alterado:** Novo adaptador de leitura DataSnap com gerador de 605 e 602 bytes idêntico ao ClientVCL, parâmetros explícitos, validações e testes golden SHA256; relatorio em docs sem PCAP nem credenciais

**Verificação:** 28 testes direcionados aprovados; leitura real de Natal em laboratório: 89 consolidado e 1141 por OS, schemas válidos

**Próximo passo/pendência:** Validar adaptador combinado, homologar diferenças de 1 OS, mapear parceiros por cidade, implementar seis abas e download sem quebrar historico

## 2026-11-05 19:28 UTC — API separada de origem Imperium e tela de historico

**Motivo:** Consulta periodo na tela publicada so acessava SQLite e nao o DataSnap; usuario selecionou Mossoro sem arquivos e o botao de extracao estava disabled

**Alterado:** Criados endpoints de extracao com historico e XLSX de duas abas, autentica via relay, UI separa botao Extrair de Consultar historico; apenas Natal parceiro 1 confirmado

**Verificação:** 29 testes Python, 10 testes JS; Python 3.14 SQLite connections closed explicitamente

**Próximo passo/pendência:** Validar parceiros e operacao Mossoro, homologar seis abas e deploy seguro sem confundir fonte de duas abas com resultado final

## 2026-11-05 19:53 UTC — Video de equipamentos: cruzamento real por serial, Nomes e validacao de Mossoro e Recife

**Motivo:** Planilha de referencia 28/10 e DataSnap per OS do mesmo dia confirmam os 40 equipamentos mais 4 chips como intersecao com Nomes; Mossoro e Recife validaram perfil DataSnap e cidade

**Alterado:** Modulo puro equipment_video_transform, perfis Natal Mossoro Recife homologados, validacao fail-closed da cidade no catalogo e UI; Assinantes e Atlas exigem outras fontes

**Verificação:** 27 Python e 10 JS; data real Mossoro 16 e 52; Recife 60 e 480; Fortaleza timeout; workbook referencia privado na pasta Runtime

**Próximo passo/pendência:** Homologar video original e fontes Atlas/Assinantes, validar seis abas geradas, integrar a tela e fazer deploy apenas completo

## 2026-11-05 20:38 UTC — Consulta periodo DataSnap para Supabase operacional, sem Excel

**Motivo:** O botao anterior so pesquisava SQLite de arquivos importados; usuario requer consulta ao vivo diretamente no clique e persistencia Supabase

**Alterado:** Novo servico imperium_supabase_live com normalizacao, lotes JSONB, estados, idempotencia e revisao por cidade, migracao SQL segura, rotas no proxy e frontend com botao de consulta real; importacao Excel agora opcional

**Verificação:** 36 testes Python e 12 testes Node passaram; Supabase operacional respondeu HTTP 404 pois duas novas tabelas ainda precisam de migracao; nenhuma alteracao de banco ou deploy em producao

**Próximo passo/pendência:** Aplicar SQL em haqzzxpocwzntyudrbch, validar sync no Supabase real e publicar worker+Hostinger juntos

## 2026-11-06 15:04 UTC — Consulta e tratativa de seriais do Imperium separadas em duas etapas

**Motivo:** Operador pesquisa periodo no Imperium, salva seriais no Supabase e so depois clica Tratar seriais para executar historico individual

**Alterado:** Nova migration de itens por serial; servico com next status export; rotas relay autenticadas; UI com progresso pausa retomada; nao obriga Excel

**Verificação:** Smoke real DataSnap Natal 05-11-2026: 1096 OS e 209 seriais; historico primeiro serial confirmado e progresso 0 para 1 com repo simulado; 45 Python e 13 JS aprovados; nao gravou no Supabase operacional

**Próximo passo/pendência:** Executar migrations no projeto haqzzxpocwzntyudrbch e homologar escrita real; integrar demais fontes para seis abas

## 2026-11-06 19:36 UTC — Vídeos auditados: Atlas por equipamento após consulta DataSnap e seriais

**Motivo:** O vídeo exige conferência de estado/localização no Atlas após coleta de equipamentos utilizados no Imperium e consulta individual; Assinantes e estoque físico independentes

**Alterado:** Novo serviço imperium_atlas_video com fila segura, retorno Atlas persistido no Supabase via evidencia.atlas_video, UI de terceira etapa e rotas Hostinger autenticadas

**Verificação:** 54 Python, 15 Node; um Atlas real resultou verificado e foi gravado no Supabase; nenhuma consulta em massa e nenhuma modificação em estoque

**Próximo passo/pendência:** Auditar relatório Atlas Por Equipamentos em lote, confirmar baixa e estoque físico via fontes próprias, implantar backend e frontend coordenadamente sem sobrescrever main local divergida

## 2026-11-06 20:00 UTC — Video Atlas revisado; export intermediario com evidencias e pendencias

**Motivo:** O video distingue Equipamentos Utilizados do Imperium, Atlas Por Equipamentos, Atlas Por Localizacao e conferencias Assinantes

**Alterado:** Validacao de identidade serial na etapa Atlas, colunas de operacao e local, export de 4 abas auditaveis Seriais Tratados/Pendencias/Conferencia Atlas/Pendencias Atlas, documentacao baseada em videos matheusdmc0

**Verificação:** 55 unittest Python e 15 Node passaram; pacote do relay Python312 importado em staging isolado; sem deploy de producao

**Próximo passo/pendência:** Publicar code review com relay/Hostinger coordenados, homologar Atlas em lote e fontes das seis abas finais

## 2026-11-09 12:40 UTC — Controle de Baixas MRO visual 09-11

**Motivo:** Exibir a fila por cidade com Mossoró em destaque e cache produtivo já coletado, sem ativar baixas

**Alterado:** static/index.html static/app.js close-control-*.js close-control.css e testes; nenhuma escrita ou consulta TOA

**Verificação:** 26 testes Node aprovados; Chrome headless HTTP200 e screenshot; integração autenticada do worker pendente de smoke em Hostinger

**Próximo passo/pendência:** Publicar interface, verificar UI autenticada e, depois, instrumentar eventos duráveis e homologar Adesão Mossoró

## 2026-11-11 16:12 UTC — Exportacoes nativas de OS do Imperium

**Motivo:** Disponibilizar os dois XLSX originais Todos e Manutencao VT com periodo na interface

**Alterado:** Nova aba Relatorios de OS; rota privada autenticada somente leitura DspGetOs; 42 colunas com datas e memo iguais ao Excel nativo, IDs longos preservados como texto; politica compartilhada Worker Hostinger

**Verificação:** 9 testes Python; testes JS de escopo data download e ponte; comparacao 10/11 com XLSX originais 889 Todos e 80 Manutencao

**Próximo passo/pendência:** Publicar relay Worker e site; verificar download protegido em producao

## 2026-11-11 16:31 UTC — Relatorios de OS publicados e verificados

**Motivo:** Registrar disponibilidade real apos validar download diario e por periodo

**Alterado:** Publicacao da main na Hostinger concluida com sucesso; Worker e relay complementar atualizados com backup preservando estoque diario qualidade e REPORTs; ativos publicos iguais ao source e acesso anonimo bloqueado

**Verificação:** Testes Python e JS dos relatorios passaram no CI; dia anterior conferido com os dois XLSX originais; periodo de dois dias validado com arquivo de 156 linhas e 42 colunas; quatro cidades NET consultadas; gate geral mantem quatro erros preexistentes documentados

**Próximo passo/pendência:** Atualizar a pagina e acessar Operacao Relatorios de OS para selecionar cidade periodo e XLSX

## 2026-11-17 12:26 UTC — Relatorios usam a credencial do runtime Imperium ativo

**Motivo:** Downloads de OS e comissoes falhavam porque a credencial do checkout legado nao podia mais ser descriptografada pelo Windows

**Alterado:** Padrao compartilhado passa a usar config credentials do runtime Imperium, respeitando a raiz configurada no ambiente; sem copiar senha nem alterar os arquivos protegidos; runtime complementar atualizado com backup

**Verificação:** Teste sintetico reproduziu a selecao do caminho antigo e passou apos a correcao; dezessete testes de credenciais OS e comissoes aprovados; consulta real OS Mossoro e comissoes Natal voltou com a credencial ativa

**Próximo passo/pendência:** Conferir todos os XLSX pela ponte publicada e registrar o resultado do gate

## 2026-11-17 12:28 UTC — Downloads restaurados e validados na ponte publicada

**Motivo:** Confirmar que a troca da origem da credencial resolveu os erros dos dois relatorios

**Alterado:** OS e comissoes retornam Excel novamente; automacao TOA responde normalmente na verificacao atual

**Verificação:** Comissoes das quatro cidades e OS bruto tratado verificadas com resposta de sucesso CRC e XML validos; dezessete testes focados aprovados; gate geral executou mais de mil testes com os mesmos quatro erros antigos de limpeza SQLite e versao fixa do backlog

**Próximo passo/pendência:** Manter a credencial no runtime Imperium ativo e evitar depender da copia protegida do checkout legado

## 2026-11-18 19:52 UTC — Vistoria diária de baixas de materiais

**Motivo:** Comparar baixas do Imperium com os saldos do técnico e o Excel SAP do mesmo dia

**Alterado:** Adicionados histórico por técnico/local, tela e cálculo de divergência. Piloto salvo em Natal, 180 locais.

**Verificação:** Testes de quantidade acumulada, importação por data, coleta incompleta, isolamento por cidade, rotas e captura real.

**Próximo passo/pendência:** Publicar relay, Worker e interface juntos. Confirmar a próxima foto do estoque e o Excel SAP de referência.

## 2026-11-24 17:25 UTC — Homologação da fila de adesão NTL/PWM

**Motivo:** O lote exibia espera após confirmação, podia rejeitar a tarefa TOA exata por encontrar uma linha apenas informativa em outra atividade e confundia smart card de TV com chip móvel.

**Alterado:** Fila consulta TOA para cada contrato, preserva resultado e auditoria por O.S., exige tarefa exata e reconhece o smart card de TV pelo tipo da captura de adesão.

**Verificação:** Testes da fila, da aprovação atualizada e da ponte oficial, com cobertura de confirmação parcial e de GPON.

**Próximo passo/pendência:** Tratar divergências de estoque, técnico e códigos ausentes somente com evidência oficial.

## 2026-11-24 20:26 UTC — Reduzir espera pela lista do Imperium na adesão

**Motivo:** A fila fazia uma consulta inicial redundante e aguardava o terminal compartilhado por até 24 tentativas.

**Alterado:** A preparação reaproveita a lista em campo do snapshot atualizado devolvido pela consulta TOA. A leitura adicional e a aprovação de cada O.S. têm limite de quatro tentativas e 15 segundos.

**Verificação:** 33 testes focados na fila, no TOA e na ponte oficial, incluindo snapshot atualizado, resposta antiga e limite de espera.

**Próximo passo/pendência:** Observar lotes reais sem reabrir envios incertos.

## 2026-11-25 11:59 UTC — Aplicar regras de mudança de endereço na adesão

**Motivo:** O ponto adicional Virtua exigia serial novo mesmo com inventário TOA completo e sem movimentação de equipamento.

**Alterado:** Libera somente o serviço de mudança de endereço para ponto adicional Virtua quando as listas de instalação e retirada do TOA estão explicitamente vazias. A assinatura segue com código apenas. Itens movimentados continuam sujeitos à conciliação.

**Verificação:** 34 testes frontend e 23 testes Python focados, incluindo alocação de miscelâneas no ponto Virtua e payload oficial sem serializados.

**Próximo passo/pendência:** Validar em produção somente com uma O.S. autorizada.

## 2026-11-25 12:49 UTC — Expor falha de estoque anterior à baixa de adesão

**Motivo:** A ponte web convertia o erro de estoque em falha de transporte genérica e o observador legado podia substituir o estado do relatório por envio pendente.

**Alterado:** Preserva a resposta estruturada de transferência incerta quando a baixa ainda não saiu. A fila consulta tentativas anteriores e cruza falhas por O.S., contrato, código e horário antes de consultar o terminal.

**Verificação:** 55 testes focados da fila e da ponte, incluindo erro estruturado, timeout genérico e bloqueio sem reenvio.

**Próximo passo/pendência:** Conciliar a movimentação de estoque pendente antes de qualquer nova tentativa.

## 2026-11-25 13:08 UTC — Priorizar Descrição Atlas antes do RETORNO em Natal

**Motivo:** O saldo do código original no RETORNO podia evitar a consulta à Descrição Atlas no servidor, e a fonte web bloqueava a baixa por falta confirmada.

**Alterado:** Consulta o grupo Atlas antes do RETORNO, usa o saldo de códigos compatíveis no técnico e registra as quantidades dispensadas na baixa oficial de Natal. O patch do servidor altera somente o caminho da API oficial.

**Verificação:** 115 testes Python focados e cinco cenários da versão instalada com leituras e transferências simuladas, incluindo timeout do Atlas e estoque zerado.

**Próximo passo/pendência:** Verificar o serviço após a recarga sem disparar baixas ou transferências.

## 2026-11-25 13:29 UTC — Retomar baixa com revalidação de miscelâneas

**Motivo:** Uma falha antes do envio ao Imperium podia deixar a O.S. permanentemente em tratativa de estoque.

**Alterado:** A fila pede revalidação somente de uma tentativa comprovadamente anterior ao POST. Se o saldo atual permitir montar a baixa sem novo complemento, substitui a tentativa anterior com garantia de idempotência. Um complemento ainda possível no RETORNO mantém a pendência.

**Verificação:** Regressão de ausência de reenvio de transferência, vínculo do log legado, confirmação anterior e dupla submissão.

**Próximo passo/pendência:** Validar no runtime com operações simuladas e verificar flags após publicação.

## 2026-11-25 16:29 UTC — Baixar OS: consulta TOA na abertura do lote

**Motivo:** O Chrome gerenciado manteve uma aba TOA e a ponte respondeu intermitentemente. Leituras de status com limite de um segundo foram registradas como desconexão.

**Alterado:** O lote de adesão consulta o contrato mesmo com status anterior indisponível. Somente o erro específico da ponte antes da consulta recebe até três novas leituras.

**Verificação:** 24 testes do lote aprovados. Consulta real com HTTP 200 e duas O.S. no TOA. Nenhuma baixa ou transferência enviada nos testes.

**Próximo passo/pendência:** Acompanhar a latência do gateway compartilhado e validar o novo ativo público após publicação.

## 2026-11-25 16:43 UTC — Preservar falhas de leitura TOA no proxy web

**Motivo:** O proxy Hostinger transformava HTTP 502 da consulta de TOA em baixa Imperium incerta devido ao metodo POST. A nova tentativa de leitura nao recebia o motivo esperado.

**Alterado:** Apenas o lookup TOA recebe erro de leitura no proxy. A causa pre-consulta conhecida atravessa a ponte para permitir a retentativa do lote.

**Verificação:** Testes do relay, Worker e lote: 50 aprovados. Consulta direta de status nas quatro categorias encontrou ambas as OS de cada contrato ainda em campo.

**Próximo passo/pendência:** Validar publicação Hostinger e acompanhar latência da ponte TOA.

## 2026-11-25 17:41 UTC — Atualização de aprovação de adesão e vistoria de estoque

**Motivo:** O lote recebeu várias listas em cache enquanto o terminal estava ocupado. A vistoria falhava antes do primeiro local por argumento de construtor indisponível no runtime.

**Alterado:** A consulta de O.S. do lote Natal pode esperar o terminal por uma leitura atualizada. A vistoria cria um cliente compatível com o runtime operacional.

**Verificação:** 30 testes Python de escopo, fila e vistoria e 31 testes JS do lote e relay aprovados. Runtime legado preparado por substituições verificadas.

**Próximo passo/pendência:** Validar as duas rotas em produção sem executar baixa nem movimentação de estoque.

## 2026-11-25 18:01 UTC — Descrições e unidades do Atlas na baixa de adesão

**Motivo:** O leitor legado rejeitava registros exatos com rótulo de grupo ou só com códigos alternativos. O estoque também não tinha o código original de alguns cabos para confirmar a unidade.

**Alterado:** O leitor mantém o código exato do cadastro, extrai apenas aliases explícitos e usa a unidade lida no Atlas para conferir o saldo alternativo quando necessário.

**Verificação:** Cinco testes do leitor e 24 testes JS do lote aprovados. Simulação com 11 materiais reais conciliou equivalências e faltas, sem transferências previstas.

**Próximo passo/pendência:** Instalar o leitor e o ajuste do runtime em produção por hashes, com backup e validação somente leitura.

## 2026-11-25 18:35 UTC — Retomada segura do lote de adesão e confirmação do técnico

**Motivo:** Consulta ocupada descarregava contratos não enviados, O.S. sem código bloqueava GPON independente e o diretório antigo conflitava com a identificação atual do TOA.

**Alterado:** A fila reconsulta indisponibilidade antes de qualquer envio, mantém a tratativa do estoque incerto e processa serviços de código único estritamente correlacionados. Identidade do técnico usa evidência recente e escopo exato com confirmação no Imperium.

**Verificação:** Testes focados de lote, histórico e identidade. Validar em produção em modo de leitura com a captura e o instalador reais.

**Próximo passo/pendência:** Publicar e validar o ativo da fila após instalar as alterações verificadas no runtime legado.

## 2026-11-26 01:47 UTC — Adesao NTL/PWM: origem online e duplicidade de atividade

**Motivo:** A fila precisa certificar a origem informada pela ponte e distinguir reabertura suspensa da atividade concluida do mesmo contrato e O.S.

**Alterado:** Consultar data selecionada somente no fluxo de adesao. A ponte so seleciona uma atividade concluida com as mesmas O.S. das suspensas no mesmo bucket. Manter validacao do arquivo/identidade aprovada e sinalizar O.S. concorrentes por serial sem vinculo.

**Verificação:** Fila JavaScript, arvore de rotas, transporte de consulta secundario e gate completo.

**Próximo passo/pendência:** Validar leitura em producao e conferir baixas pendentes no Imperium, sem reenviar.

## 2026-11-26 02:13 UTC — Adesao NTL/PWM: grupo do RETORNO e recuperacao da fila

**Motivo:** A ausencia confirmada de um codigo no cadastro Atlas bloqueava toda a OS, havia materiais identicos com codigos diferentes no RETORNO e a fila apagava ao fechar a aba.

**Alterado:** Busca no grupo so aceita nome completo, grupo oficial, unidade e saldo coincidentes. Atlas vazio confirmado segue a rotina de falta de estoque. A fila salva contratos e status por operador/data neste navegador.

**Verificação:** Fixtures de retorno e de aba interrompida, gate completo e consultas de producao em leitura.

**Próximo passo/pendência:** Conferir a primeira execucao supervisionada com o novo planejamento, sem reenviar resultados incertos.

## 2026-11-26 02:31 UTC — Restaurar XLSX do relatorio de baixas

**Motivo:** O painel legado servia o relatorio JSON, mas nao tinha a rota binaria utilizada pelo botao Baixar XLSX.

**Alterado:** Reutilizar o renderer de XLSX e a rota do painel atual no legado. O botao baixa com a sessao ativa e informa erros sem navegar.

**Verificação:** Teste do workbook, rota portada, politica do relay e gate completo.

**Próximo passo/pendência:** Verificar o XLSX do dia 25/11 na origem operacional apos publicar.

## 2026-11-26 12:45 UTC — Adesao: preservar a origem da OS ao recuperar tarefas

**Motivo:** A consulta ao TOA gerava um CSV auxiliar que o indice via como coleta de operacao. Entre capturar e revalidar, mudava o hash de origem e a fila retinha as OS.

**Alterado:** O indice ignora pastas adhesion-readonly ao selecionar a fonte de aprovacao. A recuperacao ainda consulta o CSV auxiliar e uma mudanca da coleta regular continua invalidando o escopo antigo.

**Verificação:** Reproducao da terceira tarefa e da integridade de escopo, suites dirigidas e gate completo.

**Próximo passo/pendência:** Conferir em producao apenas por consulta o caso de tres OS.

## 2026-11-26 12:55 UTC — Adesao: identificar executor atual da atividade TOA

**Motivo:** A atribuicao historica de roteamento do TOA tinha PID e nome de outro tecnico, com o login do responsavel atual. A ponte propagava a atribuicao historica ao preparar a baixa em lote.

**Alterado:** Em consulta explicita de adesao concluida NTL/PWM, usa o responsavel atual quando busca, recurso, inventario e formularios concordam no PID e nome, com o mesmo login. Evidencia incompleta continua em tratativa.

**Verificação:** Regressao de atribuicao antiga com login reaproveitado, rejeicao de provas incompletas e gate completo.

**Próximo passo/pendência:** Conferir captura e titular do estoque no Imperium sem enviar baixa.

## 2026-11-26 13:30 UTC — VoIP isolado: manter o EMTA ja cadastrado no cliente

**Motivo:** TOA repete o serial do EMTA atual nas linhas Cliente e Instalado para o ponto de telefone; o envio acabava exigindo o serial no estoque do tecnico.

**Alterado:** Na baixa produtiva de adesao em lote, VoIP isolado com EMTA identico em Cliente reaproveita o serial sem movimentar o equipamento e continua preparando as miscelaneas. VoIP com Virtua continua apenas com codigo quando o EMTA e compartilhado.

**Verificação:** Regressao com serial ja instalado, serial diferente, outro tipo de equipamento, substituicao e par Virtua/VoIP. Consulta real da OS concluida sem reenvio.

**Próximo passo/pendência:** Validar o arquivo publicado no Hostinger.

## 2026-11-26 14:08 UTC — Adesao NTL/PWM concilia executor sem movimentos e le separador Atlas

**Motivo:** O TOA pode reter o responsavel anterior em atividade improdutiva, e o nome de estoque do Imperium tem grafia diferente para um ID confirmado. O Atlas envia separador MIDAS dentro do alias do marcador.

**Alterado:** Confirmacao de executor por rota, busca e formulario mesmo com inventario explicitamente vazio em tarefas N com codigo. Grafia de estoque conferida por ID, login e nome de origem. Parser aceita apenas o separador MIDAS entre codigo e underscore.

**Verificação:** 20 testes direcionados passaram, incluindo identidade divergente, ausencia de prova de estoque, tarefas com movimentos e registro Atlas malformado.

**Próximo passo/pendência:** Validar em producao por consulta, incluindo lotes com atividades improdutivas. Nunca reenviar tentativa de resultado incerto.

## 2026-11-26 18:21 UTC — Adesao concilia executor com cadastro incompleto no TOA

**Motivo:** A rota e o inventario do TOA podem fornecer o ID correto do executor sem preencher nome e login; o login pode vir associado ao responsavel anterior na captura.

**Alterado:** Usa busca e formulario concordantes, com IDs da rota e inventario, preservando rejeicao de divergencias. Cadastra grafia de estoque validada para o ID 249803 apenas com prova da OS.

**Verificação:** Testes de regressao cobrem provedores com dados ausentes, inventario divergente e formulario sem identificacao. Suite direcionada aprovada.

**Próximo passo/pendência:** Verificar consulta e plano no runtime antes de repetir apenas baixas elegiveis.

## 2026-11-26 19:09 UTC — Mudança de endereço com equipamento opcional e descrições Atlas longas

**Motivo:** A fila exigia EMTA ou decoder em mudanças sem instalação daquele tipo. O isolador 22056394 falhava com uma descrição Atlas MIDAS de 352 bytes.

**Alterado:** O lote aceita miscelâneas sem equipamento novo em mudança de endereço com inventário explícito. Seriais efetivos continuam sujeitos a identificação, alocação e antirreenvio. A leitura Atlas aceita comprimento de dois octetos com validação do registro.

**Verificação:** 46 testes JavaScript e 19 testes Python focados. Consulta real somente leitura validou o isolador 22056394 e o marcador 22065723.

**Próximo passo/pendência:** Conferir o asset e o parser depois de publicar, usando somente leituras. Acompanhar solicitações pendentes pelo relatório sem reenviar.

## 2026-11-27 12:55 UTC — Identidade visual DOMINIUM em preto e vermelho

**Motivo:** Padronizar a interface operacional com a nova paleta e a estrutura compacta da referência do usuário.

**Alterado:** Tema visual compartilhado, menu, cabeçalho e indicadores. A animação de consulta existente usa a paleta nova sem mudança no controlador ou APIs.

**Verificação:** Chromium no desktop e a 390 px, alternância de tema, navegação, fluxo de animação e movimento reduzido. Empacotamento Hostinger.

**Próximo passo/pendência:** Validar o CSS publicado e a entrada do painel após o deploy.

## 2026-11-27 13:11 UTC — Layout de navegação inspirado no protótipo DOMINIUM

**Motivo:** Migrar a estrutura da interface de referência para o painel operacional.

**Alterado:** Menu de altura integral com grupos e gaveta móvel, cabeçalho com seletor de base e busca de módulos, Visão geral na entrada e painel reorganizado em duas colunas. Fluxos e animação existentes reaproveitados.

**Verificação:** Chromium desktop e celular, rotas diretas, navegação, escopo por base e consolidado, tema e animação. Testes de navegação do Backlog e empacotamento.

**Próximo passo/pendência:** Conferir a publicação do painel web.

## 2026-11-27 13:31 UTC — Lista diária de OS e administração DOMINIUM

**Motivo:** Evitar consulta DataSnap a cada abertura e apresentar módulos administrativos e tema claro consistente.

**Alterado:** Lista de campo por base a cada cinco minutos das 08h à meia-noite, cache volátil autenticado, Query no Estoque, superfícies claras e telas de administração com dados e permissões existentes.

**Verificação:** Testes de janelas de Brasília, renovação, falha, virada do dia, ponte privada, navegação e tema em Chromium, e gate completo.

**Próximo passo/pendência:** Conferir lista e autorização após publicar o painel.

## 2026-11-27 18:46 UTC — Baixa improdutiva da O.S. acompanhante de assinatura ou GPON

**Motivo:** O TOA pode registrar apenas uma tarefa quando o atendimento termina improdutivo.

**Alterado:** Lote Natal/Parnamirim reaproveita o codigo explicito da unica tarefa concluida para a acompanhante validada do mesmo atendimento, sem itens e apos confirmacao da principal.

**Verificação:** Regressao simulada para codigos 106 e 110, ausencia de inventario, concorrencia de atividades e retomada com confirmacao exata.

**Próximo passo/pendência:** Validar a publicacao do frontend sem executar baixas reais.

## 2026-11-27 19:21 UTC — Acompanhante improdutiva com consulta TOA do servidor Windows

**Motivo:** A resposta real apresentou uma linha de tarefa sem numero e sem codigo e nao anexou a O.S. auxiliar entre as aprovadas do TOA.

**Alterado:** A linha vazia deixa de contar como tarefa, e a lista em campo do Imperium fornece a aprovacao propria da acompanhante quando necessario.

**Verificação:** Captura de producao reproduzida em memoria sem enviar baixas e regressao do formato real do servidor.

**Próximo passo/pendência:** Conferir a versao publicada no DOMINIUM.

## 2026-11-27 19:31 UTC — Instalador do Imperium na baixa improdutiva acompanhante

**Motivo:** A O.S. auxiliar sem tarefa no TOA recebia indevidamente a identidade da O.S. principal no payload.

**Alterado:** Lote reaproveita apenas o codigo improdutivo; o backend consulta o instalador e resolve o login a partir da propria O.S. acompanhante.

**Verificação:** Leitura do instalador e login resolvido nas duas ordens de cada par real; regressao do JSON da baixa sem disparo.

**Próximo passo/pendência:** Conferir a publicacao do site e manter a baixa original conciliada.

## 2026-11-27 19:54 UTC — Prevenir falhas de escopo, codigo e vinculo nas baixas em lote

**Motivo:** A captura TOA pode oscilar ou omitir codigos e o nome exibido pode divergir do instalador no Imperium.

**Alterado:** O lote repete somente leituras transitorias, isola codigos desconhecidos e aceita variante de nome apenas com vinculo ja verificado para a ordem e para uma baixa improdutiva. Mantem trava de duplicidade e exige o mesmo codigo na confirmacao.

**Verificação:** Regressoes de escopo TOA, codigo desconhecido, movimentacao, divergencia de login, aliases e tentativas aceitas.

**Próximo passo/pendência:** Conferir o frontend publicado e a adaptacao no runtime Windows sem executar baixas.

## 2026-11-27 20:28 UTC — Separar Mesh, Virtua e VoIP e revalidar codigo improdutivo herdado

**Motivo:** Inventario TOA pode repetir o mesmo EMTA para Virtua e VoIP e reportar Mesh como serial de 12 caracteres. O codigo 410 pertence exclusivamente ao TOA.

**Alterado:** O lote usa um serial por Mesh e um EMTA por Virtua, e envia apenas codigo autorizado para VoIP compartilhado. Consulta o instalador da principal e da acompanhante para confirmar a heranca improdutiva. Impede envio de 410.

**Verificação:** Regressoes de dois e quatro Mesh, serial repetido, codigo 410, caso GPON e alias cadastrado, com simulacao sem escritas.

**Próximo passo/pendência:** Verificar a publicacao do site e a continuidade do painel Windows sem reprocessar OS.

## 2026-11-28 12:39 UTC — Adesao reconhece ICCID instalado na OS de chip

**Motivo:** TOA pode devolver o ICCID como TELEFONICO ou na lista de miscelaneas sem devolver o codigo da tarefa de chip.

**Alterado:** A fila prepara 706 na OS de envio de chip quando ha um ICCID unico na atividade concluida e tarefa executada ou vinculo exato da importacao. Preserva codigo explicito de outro resultado e exclui Smart Cards de TV.

**Verificação:** Regressao cobre assinatura concluida, Virtua com miscelaneas e chip, ICCID em miscelanea, codigo 410, status N e identidade divergente.

**Próximo passo/pendência:** Validar producao em modo leitura e usar a fila normal para novas os.

## 2026-11-28 17:28 UTC — Adesao antecipa consulta do proximo contrato

**Motivo:** A fila espera a confirmacao de cada OS e so depois consulta o proximo contrato. Mediana observada de 37,5s entre envios em 28/11.

**Alterado:** Preparar apenas o proximo contrato enquanto a ultima OS do atual aguarda confirmacao; reaproveitar a consulta sem adiantar a escrita e preservar conciliacao e aprovacao antes de enviar.

**Verificação:** Testes Node cobrem a sobreposicao por leitura, ordem dos envios e parada da fila.

**Próximo passo/pendência:** Publicar apos o lote em curso e medir em producao antes de considerar mais de um envio pendente.

## 2026-11-30 11:25 UTC — Perfis de acesso no Dominium

**Motivo:** Permitir administração de acesso por função preservando contas e sessões existentes

**Alterado:** Migração aditiva, autorização de rotas web, editor de perfis e atribuição a usuários ativos; Estoque começa com consultas de estoque; confirmação somente leitura de Dalton e Matheus como administradores em produção

**Verificação:** Migração validada com PostgreSQL em memória, usuários existentes e sessão ativa, auditoria, conflitos e RLS; testes JS dos perfis, relatórios e estoque

**Próximo passo/pendência:** Aplicar a migração no projeto operacional antes de publicar o Hostinger e validar uma sessão de perfil restrito

## 2026-11-30 11:51 UTC — Ajustar testes de navegação do Estoque para perfis de acesso

**Motivo:** A publicação parava porque o DOM de teste não implementava hasAttribute, usado para ocultar abas por perfil

**Alterado:** Simulação distingue atributo vazio de atributo ausente; o teste confirma que uma aba oculta não se torna ativa; incluído no quality gate e na publicação por alterações desses testes

**Verificação:** Testes de permissões e do menu de Estoque passaram

**Próximo passo/pendência:** Rodar pipeline e confirmar navegação publicada

## 2026-11-30 12:06 UTC — Dashboard de miscelâneas no estoque

**Motivo:** Reunir relatórios tratados, recorrências e verificação de quantidades no Dominium

**Alterado:** Dashboard por praça com indicadores, ranking, conferência por OS, importação XLSX versionada e consulta Imperium

**Verificação:** Node e unittest de permissões, rotas da ponte, rankings, importação e limites de qualidade

**Próximo passo/pendência:** Validar a rota do relay e a publicação nos ambientes operacionais

## 2026-12-03 19:39 UTC — TOA integrity audit staging

**Motivo:** Confirmed foreign AID inventory and risks in provider matching and cloud snapshots

**Alterado:** Exact AID scope, PID/login, nontruncating bridge, audit fields and Datalake partial/full reconciliation

**Verificação:** Inventory and route JS passed; 9 bridge tests; 64 Python including 18 skips

**Próximo passo/pendência:** Full gate and coordinated homologation; no live writes; Oracle metadata and events await authorized access

## 2026-12-03 19:42 UTC — TOA bridge fail-fast and schema observation

**Motivo:** Prevent repeat leases for oversized snapshots and collect metadata evidence without remapping Brazil fields

**Alterado:** Reject mismatched direct AID; observe symbolic field labels; terminal error for over-limit snapshot

**Verificação:** First full quality gate passed 1183 Python with 21 skip plus 26 portable; final focused 10 bridge tests and 2 JS scripts passed; integrated gate follows

**Próximo passo/pendência:** Read-only validation in authorized Brazil session; coordinated deployment after checks

## 2026-12-03 19:58 UTC — TOA runtime 2.6.14 homologation

**Motivo:** Avoid replacing newer production extension with older repository version; preserve legitimate resource inventory

**Alterado:** Surgical two-file patch, backup, version-specific checks, legacy source resource pool regression, operational evidence

**Verificação:** 3 real read-only lookups passed with exact contract and AID, 0/10/4 inventory and 0/9/3 materials, 378 tree nodes, authenticated; preexisting location parser assertion unchanged

**Próximo passo/pendência:** Cloudflare authenticated deployments listing failed; backend legacy lacks new endpoints; keep services unchanged until authorized deployment targets verified

## 2026-12-04 11:22 UTC — TOA runtime regression and deployment preflight

**Motivo:** Resolve stale location/manifest tests and identify real deployment targets

**Alterado:** Only runtime tests; reproducible patch and evidence of Cloudflare account mismatch and inactive legacy PostgreSQL snapshot flow

**Verificação:** Seven active extension scripts; exact patch reproduction; Worker dry-run; health checks

**Próximo passo/pendência:** Authenticate original Worker account; identify active Datalake collector/receptor before deployment

## 2026-12-04 11:49 UTC — TOA session indicator candidate

**Motivo:** Tab existence was reported as authenticated while lookup returned 503

**Alterado:** Bounded read-only session status probe, regressions and runtime-specific patch; no production restart

**Verificação:** 4 runtime tests, 7 repository tests, real probe and 2 read-only lookups after manual login

**Próximo passo/pendência:** Validate transient busy/timeout behavior before deploying; keep local collector running

## 2026-12-04 11:58 UTC — TOA session probe transient handling

**Motivo:** Avoid confusing loading or locked gateway with logout; do not fabricate authentication

**Alterado:** One retry on unknown; independent managed CDP status; regression tests and runtime patch

**Verificação:** 10 repo and 7 runtime tests; 6 DOM scenarios; real 63ms probe

**Próximo passo/pendência:** Promote after quality gate; install with backup and controlled restart outside scheduled operations; monitor old receiver not active

## 2026-12-04 12:33 UTC — Atlas automatic invalidated-context recovery

**Motivo:** Shared extension reload left NetHome stale

**Alterado:** Scoped watchdog reload, stale heartbeat/unique target/pending/cooldown guards, backup

**Verificação:** 10 simulated cases; scheduled watchdog healthy exit 0; actual prior reload and serial lookup 4.02s

**Próximo passo/pendência:** Preserve TOA and Atlas existing sessions; resolve separate import partial and inactive transport decisions

## 2026-12-04 12:46 UTC — TOA import partial diagnostics

**Motivo:** Persisted history lost in last_run and partial routes shown as waiting; installer confirmation separate from OS presence

**Alterado:** Read-only diagnostic classifier, history fallback, UI pending counts, runtime patch

**Verificação:** 2 Python 3 Node each variant; actual readback 24 not visible, 23 present

**Próximo passo/pendência:** No automatic resend of uncertain OS; validate catalog codes; controlled restart for runtime changes

## 2026-12-11 11:34 UTC — Regras operacionais de adesao e substituicao de codigos

**Motivo:** Evitar duplicidade de EMTA e confirmar seriais por servico antes da baixa.

**Alterado:** Virtua prioritaria, VOIP/portabilidade secundaria, ICCID, Mesh, decoder e troca digital. Preservar 400 e 533 e converter o codigo TOA antes de consultar o catalogo.

**Verificação:** Planejadores regionais e testes de adesao, sem baixa real de teste.

**Próximo passo/pendência:** Confirmar disponibilidade do destino 102 no catalogo de cada base.

## 2026-12-11 12:28 UTC — Recife adhesion batch scope

**Motivo:** Enable the explicit contract list for JCR-DMV without weakening stock or executor checks

**Alterado:** Frontend city and queue scope; live Recife lookup validation; regression tests

**Verificação:** 50 adhesion tests, semiauto tests and isolated Python scope checks passed

**Próximo passo/pendência:** Verify Windows panel deployment and public asset version; no real close in smoke test

## 2026-12-11 19:23 UTC — Adesao: conciliar contratos sem OS em campo

**Motivo:** Fila manual mostrava sem OS em campo mesmo com baixas anteriores confirmadas.

**Alterado:** static/adhesion-batch.js, tests/test_adhesion_batch.cjs: exibir confirmacoes exatas da base, contrato e dia; nao repetir envios.

**Verificação:** 51 testes Node aprovados; 76 testes JS de publicacao e 3 testes de pacote; QUALITY_GATE_OK; build Hostinger conferido.

**Próximo passo/pendência:** Verificar publicacao do frontend no Hostinger; nao alterar transportes nem motores de baixa.

## 2026-12-16 17:28 UTC — Baixa oficial por contratos em Fortaleza

**Motivo:** O painel de Fortaleza oferecia apenas o fluxo DataSnap de improdutivas embora a API oficial ja esteja habilitada.

**Alterado:** Aba Baixar OS usa a fila oficial para contratos importados do bucket FTZ-DMV_01 com data, atividade e executor confirmados. A lista anterior pode ser recuperada sem disparo automatico.

**Verificação:** 71 testes JS focados aprovados. Validacao de leitura do TOA confirmou o escopo FTZ-DMV_01 e o bloqueio de multiplas atividades.

**Próximo passo/pendência:** Verificar publicacao do ativo na Hostinger e confirmar carregamento do botao pela URL publica.

## 2026-12-18 12:33 UTC — Identidade DOMINIUM e abertura animada

**Motivo:** Usar emblema D enviado pelo proprietario, preservar Claro e login real

**Alterado:** SVG vetorial, referencias visuais, CSS e JS isolados; animacao pula sessao autenticada e movimento reduzido

**Verificação:** 3 cenarios Node, 10 regressao UI, 3 empacotamento; Chromium CDP 1366x768 e 390x844, cadastro e skip, sem chamadas de auth reais

**Próximo passo/pendência:** Quality gate completo, PR isolado e deploy Hostinger por workflow oficial; confirmar assets publicos

## 2026-12-22 16:21 UTC — Serial consult: pending acceptance and export

**Motivo:** DataSnap returns real pending movements with Id zero; they were incorrectly excluded.

**Alterado:** Retain valid movements, order by timestamp, clarify custody, and provide CSV/XLSX export dialog.

**Verificação:** 10 serial history tests; browser export contract test with XLSX roundtrip; JS syntax checked.

**Próximo passo/pendência:** Validate official serial route when operation gate is idle; confirm relay and frontend release.

## 2026-12-22 16:39 UTC — Official serial history web migration

**Motivo:** Official batch movement API returned exact pending history and stock in Natal in both A/S; legacy client tied to DataSnap and global gate.

**Alterado:** Dedicated read-only official worker, strict tenant and identity validation, per-city explicit enablement, no fallback on official failure, truthful source labels and export.

**Verificação:** 36 serial regression tests and XLSX; live Natal A/S and missing serial with official stock verification.

**Próximo passo/pendência:** Positive real serials from Fortaleza, Recife, Mossoro; enable only homologated profiles and verify deployment.

## 2026-12-22 16:42 UTC — Four-city serial API homologation

**Motivo:** Avoid DataSnap in Consultar Seriais, validate actual movement per city.

**Alterado:** Official A/S histories matched legacy in 8 comparisons; exact stock confirmed for three cities, pending acceptance correctly unverified for Natal. Enabled profiles can be all four once release confirmed.

**Verificação:** Four real city-specific samples, both modes, missing serial and existing stock; 8/8 complete movement key comparisons.

**Próximo passo/pendência:** Deploy relay and UI; verify both modes from all four production profiles.

## 2026-12-23 15:00 UTC — Agrupamento por contrato em Consultar Seriais

**Motivo:** Seriais de um mesmo contrato ficavam separados na consulta em lote.

**Alterado:** Cartões e exportação ordenados por quantidade, preservando empates e avulsos. Usa o contrato válido mais recente nos movimentos disponíveis ou o histórico DOMINIUM. Histórico não comprova posse.

**Verificação:** node --check static/app.js, node tests/test_serial_export.cjs e 20 testes Python de consulta e histórico passaram.

**Próximo passo/pendência:** Conferir a versão serial-groups após publicação.

## 2026-12-28 18:03 UTC — Painel Manual SAFRA compartilhado

**Motivo:** Tratativa independente da Base 106 e histórico de envios; importar HTML SAFRA diretamente e indicar EPO por contrato.

**Alterado:** Aba Manual, parser HTML/XLSX, API autenticada, snapshot Supabase independente com revisão e RLS. Nenhum dado de cliente no Git.

**Verificação:** Seis testes novos, gerador legado e permissões aprovados; importação real 27331 equipamentos e 23328 contratos, CAS e RLS confirmados.

**Próximo passo/pendência:** Publicar frontend e conferir leitura autenticada e filtros no Dominium.

## 2026-12-29 13:12 UTC — Commission reports official hybrid across four bases

**Motivo:** Official installer/product commission route verified; contract detail and displacement remain native until vendor exposes them

**Alterado:** Read-only validated hybrid, original Excel layout, fallback and source audit logs; relay 8793 active, panel 8765 unchanged

**Verificação:** 13 Python unit tests, UI proxy test; live four-base XLSX HTTP 200 and official_hybrid audit; Dec 1-28 reconciliation

**Próximo passo/pendência:** Request official contract detail and ValorDeslocamento; validate parity before remove DataSnap

## 2026-12-29 13:41 UTC — Official read-only order checks and hybrid exports

**Motivo:** Avoid city-wide DESC queries and retain the exact 42-column grid and first-by-contract ordering

**Alterado:** Scoped contract detail by base and day. Match 23 bulk fields with native supplement, fail back on inconsistency. No writes.

**Verificação:** Four bases: 16 worksheet XML comparisons and four live read-only contract checks.

**Próximo passo/pendência:** Replace native ordering and remaining 19 fields after parity validation.

## 2026-12-29 16:38 UTC — Auditoria e handoff de continuidade DOMINIUM e Samuel

**Motivo:** Preservar arquitetura, regras, evidencias e pendencias para outra conta/modelo

**Alterado:** Estado atual, ADR-006 e SYSTEM_HANDOFF_20261229.md; detalhes operacionais ficam privados no servidor

**Verificação:** Inventario, leitura de saude, tarefas, diagnostico do bot e telemetria; nenhuma escrita operacional

**Próximo passo/pendência:** Conciliar runtime com Git, versionar codigo selecionado do Samuel em privado, investigar ponte e memoria, esperar paridade API e TOA autorizado

## 2026-12-29 16:41 UTC — Aba dedicada de rotas enviadas do Painel Manual

**Motivo:** Expor historico manual ao lado da geracao e manter separado do backlog normal

**Alterado:** Index HTML, controlador manual e teste de regressao; consulta exclusiva do historico, filtros e deduplicacao preservados, sem migracao de banco

**Verificação:** 21 testes Node e verificacao estrutural Python aprovados, sem escrita operacional; teste inclui falha da base SAFRA e escopo por cidade

**Próximo passo/pendência:** Validar quality gate e publicacao web; conferir duas abas adjacentes e historico existente

## 2026-12-29 16:46 UTC — Quality gate aprovado para handoff e aba manual

**Motivo:** Validar continuidade e release antes de publicar

**Alterado:** Memoria canonica e aba Rotas Enviadas (Manual); exportador integral bloqueou uma nota historica, preservada a protecao e copia curada privada

**Verificação:** 1249 testes Python (21 skip), 14 e 12 DESC complementares, suite JS, Ruff, auditoria de segredos e build QUALITY_GATE_OK, 21 focados Node

**Próximo passo/pendência:** Publicar PR e validar asset no release web; resolver export historico com revisao de privacidade posterior

## 2026-12-29 16:59 UTC — Recuperacao da coleta programada da visao geral

**Motivo:** Evitar painel vazio apos reinicio quando lista de campo retorna cache antigo

**Alterado:** Coleta compartilhada espera leitura atualizada oficial e repete somente bases com falha; preserva cache e validacao de baixa

**Verificação:** 46 testes Node focados e leitura oficial sem cache antigo nas quatro bases; nenhuma escrita

**Próximo passo/pendência:** Verificar quality gate, deploy e visao geral nas quatro cidades

## 2026-12-31 11:14 UTC — Bancada dedicada de baixa manual DESC

**Motivo:** Atalho anterior redirecionava para outros modulos, dificultando o trabalho manual.

**Alterado:** Tela dedicada com consulta avulsa Atlas, criacao pela confirmacao nativa e selecao de OS unica com releitura, instalador e editor oficial. Sem mudar executores.

**Verificação:** Sete testes Node focados e sintaxe JS; quality gate integral aprovado: 1249 testes Python (22 skips), 26 complementares, suites JS, Ruff e build. Nenhuma escrita real.

**Próximo passo/pendência:** Validar deploy web e consulta autenticada; criacao ainda depende do catalogo nativo e nao aceita contratos de nove digitos.

## 2026-12-31 11:54 UTC — Bancada manual: layout e confirmacao oficial

**Motivo:** Cadastro nativo gravado mas leitura antiga retornou resultado nao confirmado; campos da bancada sem estilos adequados.

**Alterado:** Campos alinhados, consulta de contrato e instalador, recuperacao somente leitura apos erro/timeout, guarda de identidade e prechecagem oficial quando configurada.

**Verificação:** 9 testes JS e 4 testes unitarios Python; leitura oficial de OS existente confirmada. Sem nova gravacao de teste.

**Próximo passo/pendência:** Validar importacao CSV unitario para eventual aposentadoria do cadastro nativo; publicacao e ativacao sao etapas distintas.

## 2026-12-31 12:11 UTC — Bancada manual de desconexao com baixa em um clique

**Motivo:** Eliminar reconfirmacao redundante e separar entrada e saida de equipamentos por codigo e servico.

**Alterado:** Frontend da bancada: 430 somente retirada, 706 somente entrada, 409 troca ambas e base entrega somente entrada, 512 sem inventario; tipos editaveis e envio oficial com as validacoes originais, bloqueio de reenvio incerto. Criacao de chip usa catalogo.

**Verificação:** 12 testes direcionados Node e fixture Chrome sem escrita real: permissoes, tipos, serial duplicado, resultado confirmado e pendente, clique duplo e cadastro.

**Próximo passo/pendência:** Gate geral e publicacao do frontend; validar operacao somente por solicitacao manual, sem mudar workers.

## 2026-12-31 12:28 UTC — Bancada manual sem filtro textual de servico

**Motivo:** Descricoes de operacao variam entre pracas e o filtro escondia ordens validas.

**Alterado:** Busca de todas as OS em campo pelo contrato exato e data atual na leitura oficial fresca; baixa manual escolhe 430/409/706/512 pelo catalogo sem whitelist de nome; sugestao apenas conhecida, sem herdar codigo entre OS; escopo e validacoes de envio preservados; criacao nativa mantem catalogo restrito.

**Verificação:** 12 testes direcionados Node e fixture Chrome aprovados, incluindo servico desconhecido e selecao explicita; auditoria somente leitura do historico e consulta oficial em quatro pracas.

**Próximo passo/pendência:** Validar gate e publicar somente frontend; nenhuma baixa real de teste.

## 2026-12-31 12:38 UTC — Baixas manuais: contrato prefill e tecnicos DESC

**Motivo:** Reduzir digitacao ao nao localizar OS em campo e restringir a criacao manual da desconexao aos tecnicos identificados pelo cadastro.

**Alterado:** Somente resposta oficial vazia e confirmada copia o contrato; protege rascunho pendente e alteracoes durante a consulta. Lista e valida apenas nomes com marcador DESC no formulario manual; outras telas preservadas.

**Verificação:** 12 testes Node e fluxo Chrome com dados sinteticos: vazio, encontrado, stale, erro, edicao durante leitura, criacao bloqueada e filtro DESC. Nenhuma baixa ou criacao real.

**Próximo passo/pendência:** Usar o fluxo apos a publicacao; manter validacao nativa e cadastro de tecnicos da praca.

## 2026-12-31 12:50 UTC — Criacao manual: contexto do contrato via API oficial

**Motivo:** Historico oficial confirmou cadastro completo que a leitura DataSnap nao conseguiu interpretar.

**Alterado:** Modo registered consulta historico exato da API, valida identidade unica, UF e endereco mais recente; falha fechada sem dados completos, preserva modo fixo e bloqueia numeros ja usados.

**Verificação:** 25 testes nativos, 5 testes contra codigo staged privado, pacote montado em memoria com leitura real de Fortaleza sem escrita.

**Próximo passo/pendência:** Publicar fonte e aplicar patch privado somente em janela ociosa com rollback; ainda usa protocolo nativo para gravar.

## 2026-12-31 13:01 UTC — Manual desk: refresh signed cache without false rejection

**Motivo:** Official scoped reads generate a new cache signature even when the order is unchanged; the old equality check rejected before submission.

**Alterado:** Compare stable signed scope and exact order identity, refresh last after history and installer; submit only fresh scope using official transport. Show working, error, pending and confirmation states. No renewed automatic submission.

**Verificação:** 14 targeted Node tests passed; two live read-only scoped snapshots confirmed changed hash and unchanged stable order; installer verified by exact ID and contract. No production close submitted.

**Próximo passo/pendência:** After quality gate and deployment, operator may retry once after fresh query.
