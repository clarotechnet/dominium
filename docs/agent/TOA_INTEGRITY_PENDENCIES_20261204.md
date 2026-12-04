# Pendencias da integridade TOA - 04/12/2026

Base main db564b5 (PR #96). Nenhuma baixa real ou alteracao de
gates, credenciais, workflows n8n, banco operacional ou codigo JS
executado pelo Chrome nesta etapa.

## Extensao ativa 2.6.14

Corrigidos dois testes obsoletos, sem mudar content-main.js ou o
manifesto. O teste do parser agora executa observeLocationPayload
em VM isolada com stubs: Map/get exato, PID conflitante, PID ausente
e payload global. A varredura recursiva e somente GPS; o teste
recusa chamadas a queueLocationVisit e verifica delegacao ao
snapshot autoritativo, sem restaurar associacoes indevidas.
O teste cloud-bridge passa a esperar a versao instalada 2.6.14.

Sete scripts passaram no diretorio ativo: inventario, desconexao,
arvore, cloud bridge, parser de localizacao, trace e login (cinco
cenarios). Backup em C:/DominiumRuntime/TOAIntegrityRuntimeBackup-20261204.
Patch somente de testes: integrations/toa_cloud_bridge/patches/
runtime-2.6.14-tests-20261204.patch. Reproducao byte a byte confirmada
em copia isolada (normalizar LF para aplicar, restaurar CRLF no Windows).
Nao recarregar o navegador por causa de testes.

## Worker TOA

GET /health da URL documentada respondeu 200. Wrangler 4.124.0
instalado em staging, deploy --dry-run passou (18.04 KiB, 5.01 KiB gzip).
O comando autenticado deployments list retornou codigo Cloudflare
10007 (Worker nao existe na conta selecionada). whoami confirmou
apenas uma conta disponivel. Nao criar Worker homonimo nem reutilizar
tokens de outro servico. Para publicar, autenticar a conta autorizada
do Worker original; confirmar lista de versoes/deployments, binding
D1 e rollback antes de deploy. Nenhum deploy remoto executado.

## Datalake e fluxos atuais

A API legada 8765 nao expoe /api/toa-datalake/status nem /api/toa/v1/status.
O ambiente Windows tem outro projeto, sistematoa, com SQLite local,
publicador Firebase e API Docker/PostgreSQL 8780. A API Docker
respondeu health 200, banco ok, mas snapshots=0 e lastReceivedAt=null.
O n8n 5678 esta saudavel; listagem de workflows ativos confirmou
dois fluxos TOA de publicacao Firebase (snapshot e historico GPS),
alem do monitor Imperium. O workflow antigo de snapshots PostgreSQL
nao esta na lista ativa. A mera existencia da API Docker nao confirma
coleta em uso. Nao copiar o SQLite do DOMINIUM para outro schema,
nao reativar workflow antigo nem instalar receptor duplicado.
O codigo do Datalake da main ja inclui as correcoes do PR #96;
nao foi identificado receptor ativo desse schema nas portas verificadas.
A implantacao depende de identificar o coletor/receptor correto
ou de uma decisao explicita de migracao, sem alterar Firebase
nem as automacoes existentes. Nao declarar Datalake atualizado
em producao apenas pela integracao da main.

## Atualizacao de 04/12/2026 - Worker publicado

Apos autorizacao OAuth pelo usuario na conta correta, confirmados Worker original,
D1 e os dois bindings de segredo sem ler seus valores. Versao anterior 7:
f00cf824-1e01-419b-adff-63c776fbcd3b. Fila vazia antes da publicacao.
Os hashes dos arquivos de Worker, testes e configuracao conferiram com a main
7577ff231d2678a2fa6a67b9530b23a04881a242; 10 testes passaram.
Versao 8 enviada separadamente e validada em preview (health 200, rotas
privadas sem token 401, mesmo D1 e secrets). Deploy 100% confirmado:
412772a4-82ec-41c3-a325-146510dc1c50, deployment
4537021c-1360-4c2c-943e-d13bbdbcfece. Health 200 e rotas privadas 401
novamente na URL original. Nenhuma migracao, rotacao de credenciais ou
alteracao dos triggers. Rollback possivel com wrangler rollback
f00cf824-1e01-419b-adff-63c776fbcd3b --yes na conta correta, se necessario.

A extensao gerenciada 2.6.14 esta ativa no modo local: configuracao cloud
consultada apenas por flags (enabled=false, configured=false, URL original).
O cliente primario nao foi localizado nos diretorios esperados. Portanto
nao houve consulta autenticada completa pela fila apos o deploy; nao habilitar
modo cloud nem criar/rotacionar chaves por inferencia. TOA local segue
conectado/autenticado, sem reinicio ou baixa real. A pendencia do Datalake
permanece separada: nenhum receptor desse schema confirmado em uso.
