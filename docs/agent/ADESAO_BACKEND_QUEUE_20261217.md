# Adesão: motor backend persistente — etapa 1

Base: main 6869aaa (17/12/2026). Candidato isolado; **não ativar em produção** até homologar o transporte operacional e a interface. Não altera as regras de DESC, o Samuel, o importador, os gates existentes ou as listas de contratos em produção.

## Arquitetura

- `adhesion_batch_engine.py`: fila SQLite local (`data/adhesion_batch_queue.sqlite3`), lote por operador/cidade/data, posição, lease renovável, tentativas de leitura e diário de intenção por IdOS. A intenção é persistida antes de chamar a baixa; o IdOS não é enviado duas vezes pelo motor na mesma praça/data, e qualquer envio ainda incerto bloqueia reenvio mesmo após virada de data.
- `adhesion_batch_runtime.py`: revalida o operador e os gates oficiais antes de operar; consulta TOA, lista de OS atualizada e relatório persistente; chama o mesmo serviço validado do endpoint de baixa. Não guarda token, cookie, payload completo ou captura TOA no banco da fila.
- `integrations/adhesion_batch/planner.cjs`: subprocesso Node somente cálculo; usa o mesmo `selectCandidates`, `refreshCandidate` e `emptyContractOutcome` do lote existente. Os helpers puros copiados do navegador têm teste de paridade; divergência de regras deve bloquear o gate até atualizar ambos.
- A confirmação só ocorre com registro exato (praça, dia, contrato, IdOS, número da OS e código) e comprovação temporal consistente, com reenvio desautorizado. Código divergente permanece incerto e protegido. A resposta HTTP 200/202 não confirma baixa. Erros de leitura têm retentativa limitada, nunca o POST. Quando uma intenção fica sem conclusão, a fila consulta o relatório por até 30 minutos; depois aparece como incerta, mantém bloqueio e permite nova conciliação somente leitura.
- Mantém o plano corrente por até 120 segundos enquanto aguarda confirmação. Após interrupção ou demora, replaneja com dados novos; se o vínculo de estoque das OS acompanhantes não puder ser comprovado, permanece em tratativa em vez de repetir os itens.
- A fila não varre todos os contratos automaticamente; processa somente listas explícitas do operador. Um contrato ativo/incerto também é protegido contra baixa pelo endpoint manual; o diário incerto continua protegendo a OS após desligar o motor. Gates oficiais e verificação de escopo continuam autoritativos.

## API (backend operacional autenticado)

Feature flag: `DOMINIUM_ADHESION_BACKEND_ENABLED=1` no runtime homologado e Node disponível (`DOMINIUM_NODE` opcional). Por padrão, desligado. **Não** alterar configuração do servidor atual para esta etapa.

- POST `/api/adhesion-jobs`: JSON com apenas `profile` (natal, recife, fortaleza), `date` (data operacional atual) e `contracts` (até 300 distintos). Não admite candidatos, códigos ou materiais fornecidos pelo cliente.
- GET `/api/adhesion-jobs?profile=natal`: lotes próprios; admin pode consultar todos.
- GET `/api/adhesion-jobs/{id}`: estado por contrato e intenção por IdOS.
- POST `/api/adhesion-jobs/{id}/pause|resume|cancel|recheck`: controles com autenticação/CSRF normais. Cancelar não apaga envio incerto; recheck somente reconcilia.
- Ao desativar o recurso após algum envio, conservar o banco e reconciliar antes de liberar uma execução manual.

O motor roda no processo backend, não na aba do navegador. A interface e a ponte privada Hostinger/Cloudflare **ainda não foram migradas** nesta etapa; a fila do site continua como antes. Não ativar ambos os executores em paralelo. A integração pública deve manter os mesmos controles de sessão, autorizações, perfil e limites da ponte vigente. Mossoró permanece fora deste lote até confirmar bucket/escopo.

## Validação e próximo bloco

Testes simulados, sem baixa real: reabertura após falha, perda de lease, bloqueio de duplicidade entre lotes, estados pendente/incerto, cancelamento, autorização revogada, separação de praça/dia, proibição de DataSnap/410/430 em adesão, e planejamento com regras reais de assinatura, Virtua, VOIP, estoque, Fortaleza/Recife.

Antes de ativar:
1. Executar quality gate em checkout isolado; confirmar o pacote inclui o planejador.
2. Confirmar qual runtime serve cada cidade e suas versões, sem sobrepor o checkout operacional com alterações locais.
3. Homologar API da fila e leitura TOA/Imperium sem writes; adaptar ponte privada e painel para criar/polling de um único motor.
4. Pilotar um contrato expressamente escolhido e verificar código, equipamentos, miscelâneas, operador e confirmação no Imperium; somente então liberar lote/cidade.
