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
