# Resultados DESC

A área **Desconexão → Indicadores de desconexão → RESULTADOS DESC** abre um relatório ZIP local. O navegador valida o SHA-256 de cada PNG. Os dados de clientes e os XLSX brutos ficam fora da área web. Os nomes de técnicos aparecem no relatório da equipe.

## Geração

Use Python 3.10+ e as dependências de requirements.txt deste diretório. A partir da raiz do repositório, execute:

```sh
python -m integrations.resultados_desc.report --date 2026-12-08 --routes /caminho/da/rodada --out /caminho/resultado.zip
```

Cada arquivo segue o nome original `Atividades-{BUCKET}_DD_MM_AA.xlsx`. A geração avulsa serve para conferir históricos. Somente uma captura registrada com horário de início entra na preparação diária do bot. Um ZIP concluído é publicado de forma exclusiva. O disco deve aceitar hard links (NTFS ou ext4).

## Coleta

`collector.archive_run(root, day, export_one)` recebe os cinco resultados da mesma rodada, grava os brutos, os hashes, o número de linhas, o manifesto, os PNGs e o ZIP. O diretório final está em `root/capturas/AAAA-MM-DD`. Um erro deixa uma pasta .partial com a etapa e o motivo. Um lock órfão exige verificar se o processo terminou antes de liberar uma nova coleta.

`selenium_exporter(driver, download_directory)` usa a sessão do coletor XLSX e uma pasta de download exclusiva da rodada. O controle nativo precisa confirmar a hierarquia antes e depois de Aplicar. O arquivo original deve ter o nome correspondente ao bucket e à data. Uma planilha apenas com cabeçalho é uma rota vazia válida. A regra de serviço usa a segunda coluna Tipo de Atividade e confere se a primeira contém Normal. A média usa Duração. Uma nova versão do TOA que mude esses controles exige validação em homologação.

Para aproveitar o coletor de 12 rotas, o produtor pode fornecer os cinco brutos já validados e a evidência da opção hierárquica da mesma execução por meio do callback. A conversão XLSX→CSV do coletor de baixas perde essa evidência. A configuração de CSV do servidor é independente.

## Bot e distribuição

`install_bot_candidate.py FONTE_BOT PASTA_NOVA` cria uma cópia dos pontos de integração para homologação. Lê a mesma guarda de autorização de !eparcial, insere um comando separado e preserva o fonte. Configure DOMINIUM_RESULTADOS_DESC com o caminho absoluto do disco de relatórios acessível pelo WSL. O processo em produção só muda após promoção da candidata.

!resultado aceita MRO, PE, CE e NTL. Sem argumento prepara nessa ordem. Cada região consulta runDataSnap uma vez e exige confirmação de data, perfil e completude. A prévia usa a parcial de uma página e as três imagens do mesmo manifesto. O limite inicial de frescor é de 30 minutos desde o início da captura. Retornos com mais de uma página exigem um layout de parcial unificada. As falhas ficam no manifesto da prévia.

!resultado apenas prepara uma prévia. !edesc distribui após homologação da coleta e ativação de DOMINIUM_EDESC_HOMOLOGADO=1. testedesc e !testedesc aceitam o comando exclusivamente no grupo de teste aprovado, conferem novamente o destino em cada imagem e acrescentam TESTE à primeira legenda. Um comando em outro chat não dispara consultas ou respostas de teste. O comando de teste não consulta a lista de grupos operacionais. Cada comando aceita a sigla opcional de uma região. A resolução de destinatários exige o grupo Controladores - Desc DMV e exatamente um grupo regional com nome de desconexão entre os destinos existentes. A selecao inclui tambem exatamente um grupo de rota regional, exclusivamente entre os dois destinos ja cadastrados no !eparcial para a base. Exige identificacao da cidade no grupo DESC e ausencia de regioes conflitantes no grupo de rota (o ID previamente cadastrado confirma sua regiao) e bloqueia grupos ausentes, duplicados ou ambiguos. Grupos nao cadastrados nao recebem o resultado. A rotina de entrega grava intenção antes de transmitir e o ID do ACK após aceite. Qualquer intenção sem ACK requer conferência no grupo. Uma nova imagem para um lote já iniciado exige reconciliação. Nenhuma credencial, identificador real de grupo ou amostra operacional deve ser versionada.

## Verificação e reversão

```sh
python -m unittest tests.test_resultados_desc
node --test tests/test_resultados_desc_bot.cjs
```

Para a interface, abra um ZIP válido, alterne as quatro regiões e as três visões, confira a imagem e o download. Na promoção, guarde o index.js e os handlers anteriores no F:, registre os hashes e restaure esses mesmos arquivos para reverter o roteamento. As prévias e os registros de entrega do dia devem ser preservados.


## Alternativa CSV nativo (servidor)

A coleta CSV utiliza exclusivamente o gateway de leitura em 127.0.0.1:9341 e a sessao TOA autenticada existente. Nao muda preferencias do navegador, nao converte CSV em XLSX, nao importa OS. Confere os cinco buckets, data, formato, nomes originais, largura de linha e identidade. Bloqueia quando a importacao principal esta ativa ou incerta. Uma rota apenas com o cabecalho valido representa zero atividades.

    python -m integrations.resultados_desc.gateway_collect --root F:/DominiumResultadosDESC

O manifesto registra gateway_bucket_csv, formatos, hashes e hierarchical=null (hierarquia XLSX nao demonstrada). A contagem de tecnicos usa ID do Recurso e o login e o rotulo exibido, pois o CSV nativo nao contem Recurso (nome). Identidades conflitantes bloqueiam a rodada. A comparacao por total/regiao com uma amostra XLSX anterior nao comprova igualdade de todos os dados no mesmo instante.

Para o bot WSL disparar a coleta sob demanda, configure DOMINIUM_RESULTADOS_DESC como diretorio absoluto compartilhado com o Windows, DOMINIUM_RESULTADOS_COLLECTOR_PYTHON como caminho WSL absoluto do Python Windows com as dependencias, e DOMINIUM_RESULTADOS_COLLECTOR_REPO como caminho WSL absoluto do repositorio homologado. As tres variaveis devem ser definidas em conjunto. Sem o coletor configurado, permanece a leitura de uma captura existente. O envio operacional permanece condicionado a homologacao e autorizacao de destino; os comandos de teste continuam isolados.

A coleta sob demanda aguarda por ate cinco minutos quando a importacao principal esta confirmadamente ativa, repetindo uma captura do inicio. Estado incerto ou outras falhas nao sao repetidos. O bot informa o inicio da preparacao e os bloqueios ao chat autorizado, sem expor o traceback. O envio oficial continua condicionado a homologacao.

### Imagens do painel e revisão visual

Cada rodada continua restrita à data operacional. As três imagens após a parcial Imperium usam os agregados existentes. O Resumo tem quatro colunas, os KPIs têm cinco cartões na primeira linha e três na segunda e a Produtividade termina no quadro de serviços. O PNG mostra até três barras completas da lista ordenada que tem rolagem no painel. Todos os serviços e técnicos continuam no manifesto.

O relatório inicia um Chromium headless próprio por lote, com perfil temporário no volume de saída. Instale Chrome/Chromium ou indique seu executável em `DOMINIUM_DESC_CHROMIUM`. A fonte Inter, os ícones e o gráfico são locais. O relatório usa largura fixa de 1760 CSS px e escala de 1,5. O processo aguarda fontes e composição antes de publicar as imagens e seus hashes.

No grupo de teste já autorizado, `!testedesc visual` prepara a revisão fixa `painel-v1` com coleta atual. A reserva e a confirmação são independentes do primeiro teste, por dia, região, destino e imagem. Repetir o comando conserva a mesma reserva. O comando não aceita revisões arbitrárias. A ativação de `!edesc` continua dependendo da homologação.
