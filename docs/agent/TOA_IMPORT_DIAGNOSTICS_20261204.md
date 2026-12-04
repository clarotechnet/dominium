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

## Revisao da intermitencia e tentativa de ativacao

04/12/2026: ciclo 09:53:35 sem lookup_errors ou close_errors; inicialmente
datasnap_busy. Posteriormente ultimo ciclo sem degraded_reasons. Sessao
real verificada, coletor pronto. O preflight de lookup_contract ainda
consultava /json do gateway 9341 com timeout 1s, compartilhando o lock
da exportacao. Essa e uma causa plausivel, nao comprovacao retroativa
de cada falha. Patch runtime instalado sobre o hash original
efbabfd9d9070353adef5de8eb2b4150ab84be283b1418ebcfdf34f5f48cb208,
novo SHA256 0276aec94044f239bf5d76cbfd61647ab7ef2509baf66a9cf0fafc5230d83c85.
Backup C:/DominiumRuntime/TOALookupPreflightBackup-20261204.
Candidata C:/DominiumRuntime/TOALookupPreflight-20261204.
Testes test_toa_lookup_preflight, test_toa_secondary_session e
test_toa_session_status: 10 aprovados na candidata e no runtime.
Consulta somente leitura real: 2 OS, contrato exato, zero erros de
validacao, 688ms. Preserve serializacao da consulta e bloqueios.
Teste novo SHA256 49313873fa63a7bc70c4eb63501b5a6611a755c96ebc1dbfab324ddcde1e0dee.

Patch especifico para o runtime gerenciado (a main usa outro transporte):

```diff
--- a/toa_secondary_session.py
+++ b/toa_secondary_session.py
@@ -399,8 +399,20 @@
         wanted = _digits(contract)
         if not re.fullmatch(r"\d{5,18}", wanted):
             raise ValueError("Informe um contrato com 5 a 18 digitos")
-        if _toa_page() is None:
-            self._last_error = "TOA secundario nao localizado"
+        # Do not queue the preflight on the gateway's export/lookup lock.
+        # The independent probe still requires exactly one managed TOA page.
+        page, flags = probe_managed_state()
+        if page is None:
+            self._last_error = "Sessao TOA indisponivel ou alvo nao confirmado"
+            raise RuntimeError(self._last_error)
+        if flags is None:
+            self._last_error = "Sessao TOA nao confirmada temporariamente"
+            raise RuntimeError(self._last_error)
+        if not flags["authenticated"]:
+            self._last_error = "Login TOA necessario"
+            raise RuntimeError(self._last_error)
+        if not flags["ready"]:
+            self._last_error = "Coletor TOA ainda nao disponivel"
             raise RuntimeError(self._last_error)
         try:
             direct = self._direct_lookup(wanted, adhesion_date=adhesion_date)
```

Tentativa de restart: preflight abortou inicialmente porque coleta
iminente; depois janela ociosa confirmada e Ctrl-C enviado ao console
exclusivo do PID 6776. Processo nao encerrou em 15s. Nenhum kill
forcado, nenhum segundo backend iniciado. Recheck confirmou 8765
PID 6776 e 9341 PID 12432, API autenticada, scheduler e coleta enabled,
auto thread viva, degraded=false; last_run ainda ausente confirma
que modulos novos nao foram carregados. Diagnosticos e preflight
instalados em disco, ativacao Python pendente de restart controlado.
Nao assumir que a correção esta ativa. Catalogo local de criacao
nativa (3 servicos Natal e 1 Fortaleza) nao inclui 129/192/233,
mas nao e catalogo completo de importacao da base. Confirmar com
responsavel pelo Imperium; nao inferir equivalencia. Readback das
23 OS preexistentes confirma presenca, nao instalador; dados de
list_orders nao contêm instalador autoritativo. Cloud/Datalake
alternativos permanecem desativados intencionalmente, sem duplicar
coleta operacional. Nenhuma nova baixa/importacao manual nesta etapa.

## Ativacao autorizada e revisao de servicos

Operador autorizou expressamente manutencao, cadastro e restart em 04/12/2026.
Historico JSONL de 01 a 04/12 confirma retornos recorrentes de SERVICO NAO
ENCONTRADO para 192 CONSTRUCAO MDU GPON, 233 CONSTRUCAO MDU GPON ME e
129 MANUTENCAO REPARO NO DROP. Registros historicos sao tentativas,
nao contagem de OS distintas. CSV original confirma os codigos/descricoes;
TOAOrder.service_name remove apenas prefixo numerico e CodigoServico usa
essa descricao. TOAImportProtocol._status_for le status devolvido pelo
servidor; nenhum cadastro editavel de aliases foi localizado no runtime.
Readback de hoje nas tres bases (662 Natal, 327 Fortaleza, 33 Mossoro)
nao apresentou servicos com MDU ou reparo de drop nas descricoes consultadas.
Isso nao comprova ausencia no catalogo integral. Nenhum codigo alterado,
nenhum servico cadastrado por inferencia, nenhuma OS reenviada.

Worker ADM running indica thread viva, nao baixa ativa. Lote concluido,
current_contract vazio, 121 expired e 25 manual_review, lote manual completo.
Janela confirmada: automacao 183s, bucket 265s, importacao 11h, health-check
com gate livre. Apos tentativa graciosa anterior sem encerramento e
nova autorizacao do operador, encerramento direcionado do PID 6776 e
reabertura do backend com mesmos argumentos, PID 10604. Gateway 12432
preservado. Historico last_run recuperado: 09:12:06, 13 rotas, cinco
parciais, 24 nao importadas. Autenticacao verificada, coletor pronto,
importacao/auto/bucket enabled, flags operacionais identicas. Ultimo ciclo
sem degraded_reasons. Atlas online, fila 0, Worker Cloudflare health 200.
Consulta real somente leitura via classe atualizada 4321295: contrato exato,
2 OS, zero erros de validacao, 875ms. Diagnosticos e preflight ativos.
Frontend local atualizado; nao afirmar deploy Hostinger sem verificar.
Pendencias: identificar cadastro de servicos autoritativo ou tela especifica
indicada pelo operador; 19 OS sem confirmacao, 5 erros de servico, 23
sincronizacoes incertas. Sem novo coletor Datalake nem modo cloud ativado.

## Decisao do operador sobre excecoes de cadastro

04/12/2026: operador reproduziu SERVICO NAO ENCONTRADO no importador
nativo do Imperium (Natal; CONSTRUCAO MDU GPON e CONSTRUCAO MDU GPON ME)
e confirmou que a solucao seria cadastrar novos servicos no Imperium,
trabalho fora do escopo desejado agora. Decidiu nao cadastrar. Os codigos
192, 233 e 129 ficam como excecoes de cadastro da base, nao defeitos
pendentes de correcao do TOA. Manter descricao original, retorno visivel
no relatorio, contagem de nao importadas e fluxo normal das outras OS.
Nao criar equivalencias, novos cadastros, filtros que escondam falhas,
reenvios adicionais ou mudancas na politica de importacao por inferencia.

Verificacao 10:36:06: backend PID 10604, gateway PID 12432 preservados;
TOA connected/authenticated/authentication_verified/collector_ready true.
Ultimo ciclo 10:32:12-10:33:15: ok=true, 19 candidatos, 1 baixa confirmada,
zero close_errors, zero datasnap_busy, zero csv_errors. Um lookup_error
com motivo literal ValueError: multiple_toa_activities, protecao de
ambiguidade preservada; degraded=true permanece honesto. Nao representa
uma indisponibilidade observada da sessao. Atlas online (ageMs=335,
zero consultas pendentes), watchdog healthy sem reload. Proxima importacao
11h ainda nao executada. Historico 09h preservado.
Pendencias de 19 presencas nao confirmadas e 23 sincronizacoes de instalador
permanecem em tratativa, sem reenvio por suposicao. O modo local permanece
operacional; cloud queue e Datalake separado seguem inativos, nao homologados
como transportes ativos. Nao interromper operacao para ativa-los sem
necessidade comprovada. Nenhuma OS, estoque, senha, agenda ou cadastro
alterado nesta verificacao.
