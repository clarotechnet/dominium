# Adesão backend: integração e piloto — etapa 2 (candidata)

A fila agora tem caminho explícito painel > Hostinger > Worker privado > backend. Não publicar isoladamente o novo frontend em runtime antigo. A checagem GET do motor é obrigatória: se indisponível, a UI bloqueia o início e nunca cai silenciosamente no executor antigo. O painel pode ser fechado, reaberto ou recarregado, e recupera os lotes por operador/cidade, inclusive a situação de cada OS. Pause, resume, cancel e recheck são endpoints distintos; transporte incerto exige conferir a lista, sem novo POST automático. Ao trocar de cidade/operador, a lista digitada é descartada.

## Autorização da ponte

- Hostinger valida sessão/CSRF e usa a identidade real do usuário, nunca o papel de transporte atribuído a um viewer gerenciado. Só admin/controller.
- Worker aceita apenas os endpoints exatos de fila, com um único parâmetro profile e corpo limitado; serviço VPC fixo 8765. Não repassa cookie, CSRF ou cabeçalhos de identidade do navegador.
- Backend verifica bearer configurado em DOMINIUM_ADHESION_RELAY_TOKEN somente nestas rotas, apenas loopback; busca o operador ativo na fonte de identidade atual e confirma o papel. Não cria sessão genérica; não amplia outras rotas.
- Estágio requer que o runtime operacional disponha da mesma identidade de usuário que o painel. Configurar o segredo pela configuração protegida em coordenação com o Worker, nunca no código/painel.
- Admissão de lote e baixa HTTP legada são serializadas por base. Contratos ativos/incertos continuam protegidos pelo diário. Uma requisição antiga marcada adhesion_batch é recusada nas bases migradas. A validação de exclusividade deve abranger **todos** os outros serviços que escrevem diretamente no Imperium, inclusive rotinas automatizadas externas ao processo; ainda não demonstrada no ambiente produtivo.

## Configuração de implantação

Globais desligadas por padrão. Nesta fase, todos os ambientes continuam com configuração anterior, sem alteração de processos ou credenciais.

- DOMINIUM_ADHESION_BACKEND_ENABLED=1: inicializa o motor.
- DOMINIUM_ADHESION_BACKEND_PROFILES: lista explícita separada por vírgula das bases habilitadas. Ausente = nenhuma.
- DOMINIUM_ADHESION_BACKEND_WRITE_PROFILES: subconjunto das bases habilitadas que podem escrever. Ausente = simulação. O modo é gravado por lote e conferido novamente no executor; uma simulação nunca pode virar baixa real por mudança de configuração.
- DOMINIUM_ADHESION_BACKEND_BATCH_PROFILES: subconjunto das bases com escrita liberada em lote maior. Sem configurar, criação de lote real limitada a 1 contrato por solicitação; após piloto validado, permitir até 300. Não alterar o modo/lista de um lote existente.
- DOMINIUM_ADHESION_RELAY_TOKEN: segredo de transporte protegido, correspondente ao IMPORT_TOKEN da ponte. Não é token de usuário.

Modo shadow: executa consulta TOA, lista atualizada, planejamento e revalidação das candidatas; mostra OS, códigos e contagem de equipamentos/materiais planejados. Não cria intenção de baixa nem chama o transporte. Pode registrar evidência local de leitura como a consulta já existente, mas não escreve no Imperium. Simulação não é comprovação de estoque, transferência, aceite ou callback real.

Antes da implantação: confirmar compatibilidade do runtime ativo, backups no HD, identidade de usuários, comportamento de todas as rotas antigas, isolamento por base, proteção de outras rotinas, release dos três componentes coordenado e rollback. Confirmar primeiro o modo shadow. Piloto real: escolher contrato ainda em campo e inequivocamente finalizado no TOA; confirmar identidade, código, estoque, seriais e miscelâneas antes de ativar; conferir readback no Imperium e relatório persistente antes de aumentar limite. Preservar Samuel/DataSnap e DESC. Mossoró continua fora do escopo do lote de adesão até homologar suas regras.
