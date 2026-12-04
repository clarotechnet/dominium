# Atlas - homologacao de integridade, 04/12/2026

Candidata isolada; NAO instalada, NAO recarregada, NAO implantada.
Base main ab250a1947f490f69c3e9a6cf5611d70671839ee.
Runtime real 2.6.14 e fonte central 2.6.3 tratados separadamente.
Nao instalar a extensao central antiga sobre a versao operacional.

## Riscos tratados

ATL-001: exige correspondencia exata em uma ficha de equipamento,
rejeita ficha divergente ou multiplas fichas distintas que correspondam.
ATL-002: ordena datas de movimentacao, rejeita cronologia conflitante,
separa numero_contrato da ultima movimentacao de contrato_historico.
Nunca afirma posse atual apenas pelo Atlas.
ATL-003: MAC vizinho so pode ser aceito quando ambos os identificadores
constam na mesma ficha. Candidato sem vinculo permanece nao confirmado.
ATL-004: exige exatamente um enderecavel em negrito pertencente a ficha,
nao escolhe primeiro, nao inventa codigo. Confirmacao no Atlas NAO
autoriza baixa nem substitui estoque/atividade no Imperium e TOA.
ATL-005: contrato de evidencias versionado 1, validado independentemente
pelo Bot e AtlasBridgeClient. Sem eco da solicitacao como prova.
Bot nao agrupa registros verificados com legados ou com identidades,
contratos/localizacoes divergentes. Comprovante nao confirmado quando
so ha contrato historico. Legados continuam disponiveis para testes
historicos, nao entram pela nova validacao de consulta operacional.
ATL-006: paginas do endpoint esperado, inteiras, limite anunciado e
erros de paginacao nao podem ser confundidos com resultado completo.

## Candidatas e testes

Runtime: C:/DominiumRuntime/AtlasIntegrity-20261204/content-atlas-main.js
Original preservado em original/content-atlas-main.js.
SHA256 original: 6b6fc32d8f563baf7f6db7599024ff5a7538d2bbac7e1700d32ffdefd1e8fcd1
SHA256 candidata: 506c1415e6205ff5ce45f1c2c24c1253a1c9c4cbea474c6eeee69d90c30be76c
Patch runtime em integrations/serial_consult/patches/runtime-atlas-identity-20261204.patch.
Fonte central modificada separadamente.
Bot isolado: /home/technet/AtlasIntegrity-20261204.
Patches especificos index.js, src/atlasMultiResult.js, src/comprovanteAtlas.js.
Copiar atlas_identity_contract.js como src/atlasIdentity.js no Bot.
Teste sintetico test_atlas_identity_multi.cjs no src/ do Bot.
Os patches nao incluem codigo operacional completo, segredos ou registros de clientes.

19 testes do coletor central e os mesmos 19 do runtime candidato;
9 testes de contrato JS; 11 testes de cliente Python; 21 testes
do Bot isolado (16 preexistentes e 5 novos). Nenhuma escrita de OS.
Consulta real somente leitura pelo coletor EXISTENTE de serial
ja autorizado: resposta correta, 11 linhas historicas, sem parcial.
Nova logica pura aplicada ao retorno estruturado em memoria:
identidade mesma ficha, negrito unico, cronologia confirmada,
localizacao mantida, consumidor aceitou payload reconstruido.
Nao e teste ponta a ponta do coletor novo, nem benchmark da rede.

## Publicacao/implantacao

Branch de homologacao separada. Nao mesclar ou atualizar apenas um lado:
cliente exige evidencia nova; resultado legado seria recusado.
Antes da implantacao, validar outros equipamentos reais autorizados
(EMTA, decoder, smart, mesh, ausencia e casos ambiguos), testes do
fallback Python se ativado (nao homologado com novo contrato),
formatacao de grupos e comprovantes; verificar consumidores/deploys
do cliente Python. Definir janela ociosa, backups e rollback coordenado.
Recarga da extensao compartilhada exige revalidar abas TOA e Atlas;
preservar login, Chrome, filas e configuracao. Nao interromper OS ativa.
Depois smoke read-only e monitoramento de erros. Nenhum cache novo,
fila persistente, consulta em massa ou alteracao de estoque nesta fase.
Pendentes ATL-007 a ATL-015 e homologacao operacional desta candidata.
