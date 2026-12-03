# Homologacao de integridade TOA - 03/12/2026

PR #96. Codigo da main na base d75cbfe; primeira versao publicada 4cac5f9.
A extensao instalada no servidor gerenciado ja era 2.6.14, mais recente
que a arvore 2.6.3 do repositorio. Nao substituir pela versao legada.
A versao ativa ja separava estoque de recurso e movimento por AID.
Aplicado patch cirurgico nos dois JS, preservando as regras de pools,
contatos, rota, desconexao e login, sem copiar codigo privado integral.

## Evidencia operacional

Antes da recarga: adaptador loopback 9341 saudavel, backend 8765
autenticado e sem consulta ocupada, lote DESC completed.
Apos recarga do Chrome gerenciado (mesma sessao): marker
toa-integrity-20261203, 378 nos na arvore, conectado/autenticado.
Tres consultas somente leitura verificadas antes e depois, todas
HTTP 200, contrato exato, escopo AID correto e validacao sem erros:
- 2 OS, inventario vazio;
- 2 OS, 10 itens, 9 materiais;
- 1 OS, 4 itens, 3 materiais.
Metadados AttributeDescription e inv_change_invid nao apareceram
nessas tres respostas; permanecem observacao opcional, nao regra operacional.

Os testes da extensao de inventario, DESC, rota, identidade, cloud bridge,
trace e login passaram. Teste de parser de localizacao falha identicamente
na 2.6.14 anterior e na candidata (assertion textual skipVisit); nao foi
alterado o modulo de localizacao. O teste de versao da ponte no staging
foi atualizado somente para reconhecer a 2.6.14.

## Recuperacao e reprodutibilidade

Backup: C:/DominiumRuntime/TOAIntegrityRuntimeBackup-20261203.
Patch relativo a raiz da extensao 2.6.14:
integrations/toa_cloud_bridge/patches/runtime-2.6.14-integrity-20261203.patch.
Aplicar somente apos confirmar hashes do baseline (SHA256):
- content-main.js: f5f85c2e66bb2534e41d3c46cd27154ad2576fc62de44f25b6fe53e76b66bde1
- toa-inventory-core.js: 1a9ec1b56379954af2bc93a41d7ef6b0eb773df5251722790dbd2107a327d4de
Hashes ativos apos instalacao:
- content-main.js: 1b15e3e5056d795b52cfe3f597d22a69eb0b9f1025a1d5f0fa9d2282612df762
- toa-inventory-core.js: f7aa5c8841d93c0f17a279cdbb0373af56cef8c17265339c3835cbcff2486336

Preservar bytes/hashes e os arquivos adicionais da extensao local. O ZIP
2.6.3 historico do repositorio nao e substituto da 2.6.14 ativa.
Nenhuma baixa real, transferencia, alteracao de gates ou reinicio do
Windows/Python nesta homologacao. Worker TOA responde health 200,
mas codigo implantado e disponibilidade de deploy autenticado devem
ser verificados antes de substituir. Backend legado na porta 8765 nao
expoe os endpoints /api/toa/v1/status nem /api/toa-datalake/status (404):
nao copiar novos modulos de Datalake para esse processo por inferencia.
