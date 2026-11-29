# Fortaleza ? baixa improdutiva por lista (29/11/2026)

Botao dedicado em Baixar OS para ate 300 contratos explicitos de Fortaleza, com data original da atividade TOA separada da data operacional atual do Imperium. Codigos aceitos inicialmente: 101, 106, 125, 306, 312 e 404. O catalogo nativo permanece obrigatorio. Nunca envia materiais, equipamentos, codigo produtivo ou troca de instalador. Tarefas ausentes, codigos desconhecidos e atividades ambiguas ficam em tratativa. Sem repeticao automatica de POST.

A ponte usa rota dedicada /api/fortaleza-improductive/orders/{id}/close?profile=fortaleza. Hostinger valida sessao, CSRF, perfil operacional e vinculo Imperium confirmado com controlador da base. O Worker valida o token privado, escopo e payload e encaminha ao relay autenticado. O relay reconsulta o TOA e a lista Imperium, confere a OS exata e a data, verifica a ausencia de movimentacoes e de tentativas anteriores, e envia uma unica baixa pelo runtime ja existente na porta 8765. Confirma pelo relatorio e saida de campo. O endpoint oficial, o runtime local e as regras/agendas da desconexao nao sao alterados.

Instalacao: scripts/install_fortaleza_improductive_relay.py (dry-run por padrao, --apply cria backup). Reiniciar somente o relay quando estiver ocioso, usando o watchdog existente. Homologar o Worker e publicar a interface pela CI. Nao ativar varredura geral.

Testes: 94 Node e 38 Python aprovados (incluindo regressao de desconexao e autorizacao); verificacao real sem envio em contrato 5138020, OS 2668284239, codigo 106. Contrato 5507140 possui duas OS produtivas 409. Piloto anterior de 10 OS confirmadas pelo runtime local. Nenhum envio real durante a homologacao da nova ponte.

Limite: somente Fortaleza nesta modalidade. Os outros perfis e a API oficial de Natal permanecem no fluxo existente. Identidade sem vinculo validado deve ser tratada pelo administrador no fluxo oficial de conta.
