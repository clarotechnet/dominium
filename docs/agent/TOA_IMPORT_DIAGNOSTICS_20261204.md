# Diagnostico de importacao TOA, 04/12/2026

Auditoria das 09h: 13 rotas, cinco parciais. 19 OS sem confirmacao
apos resposta incompleta/timeout (FTZ 4, Recife 3, PWM VT 12).
Cinco retornos SERVICO NAO ENCONTRADO (NTL 192 x3, 233 x1;
FTZ 129 x1). 23 OS preexistentes com sincronizacao de instalador
nao confirmada. Contagens de OS e de instaladores sao distintas.
A leitura autorizada /api/orders?status=all, nos tres perfis, retornou
as 23 preexistentes e nao mostrou as outras 24 na data de hoje.
Ausencia da lista nao prova que uma escrita incerta nunca ocorreu.
Nenhuma OS reenviada, nenhum codigo substituido por suposicao.

Correcoes: preservar exibicao de last_run via historico persistido
sem alterar o estado interno do scheduler; classificar retornos em
issue_counts separados no relatorio de rota e audit JSONL;
marcar tratativa quando ha sincronizacao nao confirmada. UI rotas
parciais deixa de mostrar Aguardando proxima rodada; historico
mostra contagem de OS nao importadas separada de sincronizacao.
Compativel com registros antigos sem issue_counts. Sem alterar
transporte, payload, retry, filtros de cidade, agendamento ou gates.
Main e runtime possuem implementacoes diferentes, patch especifico
sobre runtime validado. 2 testes Python e 3 Node em cada variante;
checks de sintaxe. Implantacao runtime pendente da verificacao
de qualidade e janela ociosa. Catalogo de servicos deve ser
validado na base respectiva; nao presumir equivalencias.
Datalake antigo e cloud mode continuam inativos; nao duplicar coleta.

## Publicacao e instalacao dos arquivos

Quality gate final aprovado (79,48s) depois de normalizar CRLF do staging
para os blobs LF versionados; arvore c02f26597c194f6eade37ce94b4d2b10c6f6666b.
Commit main 33d06af9f0ce03c3ff167703b024f2348f4fe873.
Patch runtime reproduzido exatamente em texto. Arquivos app.py,
toa_automation.py, static/app.js e helper/testes instalados com backup
em C:/DominiumRuntime/TOAImportAuditBackup-20261204, hashes conferidos,
2 testes Python, 3 Node e checks de sintaxe aprovados na pasta ativa.
PID 6776 e gateway 12432 preservados. Backend continua com modulos
antigos carregados; ativacao dos novos campos requer restart controlado.
Coleta entrou em execucao ao fim da instalacao; nao interrompida.
TOA authentication_verified/collector_ready=true; Atlas online, fila 0.
Ultimo ciclo auto 09:46:54-09:47:57 retornou ok=true, dois lookup_errors
(RuntimeError: TOA secundario nao localizado), degraded=true, sem
close_errors. Sessao verificada novamente online. Nao inferir causa
dos erros transitorios nem esconder aviso. Nenhuma baixa ou importacao
manual executada nesta etapa. Datalake/Cloud mode continuam separados.
