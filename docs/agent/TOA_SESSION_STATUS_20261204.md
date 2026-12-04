# TOA - verificacao de sessao, candidata 04/12/2026

Apos deploy do Worker versao 8, GET /health retornou 200 com o User-Agent
do DOMINIUM; nao houve alteracao do Worker nesta etapa. O transporte local
reportou autenticado quando consultas retornavam 503
(toa_resposta_busca_invalida) e a tela de login estava presente.
Causa confirmada em TOASecondarySession.public_state:
authenticated=connected, sem verificar a pagina.

O operador fez login manual. Duas consultas reais somente leitura
retornaram 2 OS cada, inventario 0/10 e materiais 0/9, validacao sem
erros, tempos 531/469 ms. A terceira foi bloqueada por
multiple_toa_activities; preservado o bloqueio, sem selecionar OS por
suposicao. Nenhuma baixa ou movimentacao.

Candidata: probe CDP somente leitura, restrito ao endpoint local e ao
adaptador gerenciado existente, retorno exclusivo de flags booleanas.
Nao le valores dos campos, nao submete login nem contorna desafios.
Distingue aba conectada, evidencia DOM de login e coletor pronto.
Nao representa garantia de que a sessao remota nao expire depois da
leitura. Erros ou dados ausentes nao equivalem a autenticacao.

Runtime: aplicar somente o patch especifico aos dois modulos originais,
adicionar toa_session_status.py e executar os testes focados. Preservar
as regras adicionais de escopo/identidade do runtime. A candidata local
passou 4 testes (incluindo o teste de captura ja existente) e o probe
real retornou conectado/autenticado/pronto, sem consulta mutante.
A main recebeu candidata equivalente e 7 testes focados passaram.
Nao reiniciar backend nem gateway nesta etapa. O controle de
desconexao usa connected/authenticated; validar comportamento durante
timeout/busy antes de promover. A correcao do indicador nao esta ativa.
O TOA local voltou a responder apos o login do operador.

Worker Cloudflare versao 8 ja publicado e verificado, credenciais
preservadas. Modo cloud da extensao desativado; Datalake antigo sem
receptor ativo confirmado. Nenhum novo fluxo habilitado por inferencia.
