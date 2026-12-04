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
