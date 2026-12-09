# ContaView — estado de continuidade

## Retomada em outro ambiente — 08/12/2026

- A continuidade foi solicitada no repositório público `LFMartins94/Dashboard`, na ramificação `continuidade-v2-20261208`. A ramificação `main` pode acionar implantação e migrações em produção pelo workflow histórico; não foi alterada nesta transferência. `AGENTS.md` contém a direção vigente Streamlit v2 e a autorização de continuidade automática entre etapas.
- A validação integrada na nuvem está pendente: a tela de acesso do v2 foi aberta no aplicativo privado de teste, mas não houve confirmação do cadastro dos segredos nem teste, pela interface publicada, de login, upload, conciliação, auditoria, Excel e Assistente. A integração dos serviços com o staging e a IA passou com dados fictícios, conforme o registro abaixo.
- Arquivos `.env`, credenciais, senhas, planilhas de clientes, dumps, diretórios temporários e ambientes virtuais não devem ser enviados ao Git. No novo ambiente, obtenha os segredos por canal seguro ou reconfigure-os com o usuário. Os arquivos de preparação dos segredos e a senha temporária estavam apenas na máquina anterior; não se presume que estejam disponíveis no novo ambiente.
- O aplicativo Streamlit de teste usa `CONTAVIEW_V2_STAGING_URL`, `CONTAVIEW_V2_STAGING_LEITURA_URL`, `APP_SENHA_HASH` e `OPENAI_API_KEY` como segredos. Confira sua configuração sem imprimir os valores e use somente dados fictícios no staging. O projeto não deve ser considerado pronto para uso operacional até concluir a validação e os controles de implantação.
- O dump e a cópia restaurada sem criptografia permanecem na máquina anterior e não são versionados. A cópia criptografada e seu SHA-256 ainda não foram confirmados; preserve as cópias existentes até essa confirmação. Não criar projeto Supabase adicional, gerar cobrança ou aplicar migração em produção sem cumprir as restrições vigentes.
- Revisão de continuidade: `README.md` foi reescrito para o Streamlit v2; `etapas.md` e `docs/DESIGN_SYSTEM.md` identificam o conteúdo anterior como histórico. Foram removidos 166 arquivos de cache Python; os sistemas legados e backups foram preservados. A suíte v2 executou 53 testes: 43 aprovados e dez integrações PostgreSQL ignoradas nessa execução por falta da URL de teste; integrações locais anteriores estão registradas abaixo. Houve aviso de permissão na limpeza de pasta temporária do Windows após a suíte, apesar do código de saída de sucesso.

## Continuidade e validação integrada — 03/12/2026

- O usuário autorizou a continuidade automática das etapas após testes e documentação, sem pedir nova aprovação entre elas. `AGENTS.md` foi atualizado. Continuam vigentes as restrições explícitas de produção, dados reais, proteção de segredos, backup e ausência de novos projetos ou cobranças.
- Etapa em andamento: validação integrada do v2 em ambiente privado de testes na nuvem, somente com dados fictícios. O aplicativo já existente `contaview-teste-escritorio` foi confirmado como privado, com acesso limitado às pessoas convidadas. Foi preservado o teste anterior e adicionada a página `contaview_v2_teste` no commit `cd92b5f` do repositório privado de testes. A instalação na nuvem terminou e a página abriu a tela de login; o acesso ao v2 após login ainda não foi validado.
- Um fluxo completo via serviços locais conectados ao staging fictício passou: importação CSV, par automático, confirmação de par sugerido, revisão de ocorrência, geração e leitura de Excel e chamada de consulta à OpenAI com dados fictícios. Isto valida a integração com o banco e IA, mas não substitui o teste da interface publicada no navegador.
- O Streamlit precisa das novas entradas `APP_SENHA_HASH`, `OPENAI_API_KEY` e `CONTAVIEW_V2_STAGING_LEITURA_URL` em seus segredos, preservando a `CONTAVIEW_V2_STAGING_URL` já existente. Por exigir entrada manual de credenciais, ficou preparado o arquivo ignorado `.env.staging.cloud_manual` com as três novas linhas em formato TOML; a senha temporária para testar a página está no arquivo ignorado `.env.staging.senha_teste`. Não copiar conteúdo desses arquivos para o chat ou Git. Após o usuário inserir os segredos no painel privado e devolver o controle, testar login, upload fictício, conciliação, auditoria, download Excel e Assistente pela interface de nuvem.
- Nenhum banco ou esquema de produção v2 foi criado ou migrado. O aplicativo permanece apenas para dados fictícios; a cópia criptografada do dump e seu SHA-256 permanecem pendentes de confirmação.

## Credencial somente leitura do Assistente — 03/12/2026

- **Etapa concluída em desenvolvimento e staging fictício:** criado o papel `contaview_v2_staging_leitor` no projeto existente, com LOGIN, NOINHERIT, sem superusuário, criação de banco, criação de papel ou BYPASSRLS. Não tem USAGE em `public`, não pode criar objetos no staging e usa transações somente leitura por padrão. Seu acesso é limitado às colunas necessárias de importações, lançamentos, revisões de pares e revisões de auditoria, com RLS ativa e políticas SELECT específicas. Não recebe SELECT sobre `dados_originais`, observações ou tabela de empresas.
- O código usa `RepositorioAssistente` e uma conexão exclusiva, exigindo a credencial de leitura do staging; não recorre à conexão de escrita se a credencial estiver ausente ou inválida. Empresa e lote confirmado são validados no serviço. O modelo continua recebendo apenas agregados; a conexão do Assistente precisa ler históricos e outros campos contábeis localmente para executar as regras determinísticas.
- A configuração foi testada primeiro no PostgreSQL local isolado, depois aplicada ao staging. Dez testes de integração locais passaram; o papel de teste autenticou com SCRAM, consultou as três ferramentas e não conseguiu gravar, ler dados originais ou acessar o esquema legado sintético. No staging, as três consultas passaram com lote fictício; o papel não conseguiu INSERT, UPDATE, DELETE, CREATE TABLE ou SELECT da coluna `dados_originais`, inclusive após tentar desabilitar a transação somente leitura. A ausência de USAGE em `public` foi verificada. Os testes dirigidos de interface e Assistente passaram, com o aviso conhecido de limpeza de pasta temporária do Windows.
- A credencial de staging foi gerada em `.env.staging.assistente`, ignorado por Git e Docker; não publicar nem copiar seu conteúdo para o chat. Para a futura validação na nuvem, configurar `CONTAVIEW_V2_STAGING_LEITURA_URL` nos segredos privados do aplicativo Streamlit. Ainda não foi configurada na nuvem, nem existe credencial correspondente de produção; o v2 completo não foi publicado nesta etapa.
- A configuração do papel e das políticas foi aplicada como provisionamento explícito, sem nova migração Alembic. Não houve alteração no esquema antigo nem migração no esquema de produção v2. Um papel de produção exigirá preparação e controles próprios antes da implantação. A confirmação da cópia criptografada do dump e do SHA-256 permanece pendente.
- Histórico: validação integrada em ambiente privado de testes foi autorizada em 03/12/2026 e está em andamento, conforme registro vigente acima.

## Assistente de consulta — 02/12/2026

- **Implementação inicial concluída localmente:** o Assistente oferece três perguntas selecionáveis sobre totais de débito/crédito, conciliação e ocorrências pendentes. A consulta parte da empresa e da importação confirmada selecionadas; não recebe SQL nem aceita parâmetros de empresa ou lote solicitados pelo modelo. Não executa alterações, confirmações ou aprovações.
- Somente agregados numéricos e categorias fixas são enviados ao modelo: históricos, nomes, documentos, contas, dados originais e observações não são enviados. O resultado consultado é exibido junto à resposta para conferência; a última resposta fica na sessão e é limpa na troca de empresa/lote ou saída. Perguntas livres, detalhamento nominal e histórico persistente de conversas não foram implementados nesta primeira versão.
- Modelo padrão `gpt-6-luna`, substituto recomendado pela OpenAI para o `gpt-4o-mini` (desligamento anunciado para 14/01/2027): https://developers.openai.com/api/docs/deprecations. A chamada de ferramenta do GPT-6 Luna em Chat Completions usa `reasoning_effort=none`, de acordo com https://developers.openai.com/api/docs/models/gpt-6-luna. Não há troca automática para outro modelo quando indisponível.
- Validada uma chamada real com chave local e exclusivamente lançamentos fictícios: o modelo executou a ferramenta e retornou uma resposta. Não houve teste real com dados de clientes. Onze testes dirigidos de serviço e interface passaram, incluindo rejeição de ferramenta/parâmetros indevidos, ausência de dados identificáveis nas requisições e limpeza da resposta ao trocar de lote. Nove testes de integração em PostgreSQL local isolado passaram, incluindo consulta de lote confirmado e bloqueio de consulta entre empresas. Houve o aviso já conhecido de permissão na limpeza de pasta temporária ao fim dos testes de interface.
- Histórico: naquela data as funções do Assistente ainda compartilhavam o papel de escrita. A credencial somente leitura foi implementada e validada localmente e no staging em 03/12/2026, conforme o registro vigente acima. A interface v2 completa e o Assistente continuam sem publicação ou validação no Streamlit Cloud; as condições de acesso e retenção do provedor ainda precisam ser conferidas para uso com dados reais.
- Histórico: a preparação da credencial somente leitura foi autorizada e concluída para os ambientes de teste; ver próxima etapa no registro vigente.

## Exportação para Excel — 02/12/2026

- **Etapa concluída localmente:** botão na conferência do lote confirmado da empresa selecionada gera, em memória, um Excel com resumo, lançamentos, conciliação e ocorrências atuais de auditoria. O arquivo identifica empresa, competência, arquivo e aba de origem. Apresenta linhas de origem para rastreabilidade, sem IDs do banco ou dados originais técnicos.
- O relatório distingue pares automáticos, confirmações manuais, sugestões pendentes, lançamentos sem par e casos ambíguos. A auditoria informa o estado e a observação mais recentes; marcar ocorrência como revisada não confirma o par. O arquivo representa a conferência calculada no momento da geração; novas decisões exigem gerar novamente.
- Conteúdos textuais são gravados como texto literal para evitar interpretação como fórmulas ou links. Valores monetários dentro da precisão do Excel são células numéricas; valores maiores são exibidos como texto para preservar os centavos. Textos ou conjuntos acima dos limites de célula ou linhas são recusados, sem truncamento silencioso.
- Validação com dados fictícios: 17 testes dirigidos de exportação, conferência e interface passaram, incluindo leitura do Excel, tipos de células, separação de estados e integração do botão com empresa e lote selecionados; os quatro testes de exportação passaram novamente após a verificação de limite de linhas. Compilação Python sem erros. Houve aviso de permissão na limpeza de pasta temporária do Windows após os testes de interface, apesar de seu resultado aprovado.
- Nenhuma migração, alteração de banco ou publicação foi necessária nesta etapa. O teste do download na aplicação v2 publicada e a validação pela contadora continuam pendentes; não considerar a aplicação pronta para uso operacional. A confirmação da cópia criptografada do dump permanece pendente.
- Histórico: o Assistente inicial foi autorizado e implementado localmente conforme o registro de 02/12/2026 acima; as pendências operacionais estão registradas naquele trecho.

## Direção e próxima etapa vigentes — 01/12/2026

- O usuário confirmou o Streamlit v2 como arquitetura vigente. `AGENTS.md` foi atualizado; os registros abaixo sobre Django, Railway, Reflex e suas próximas etapas são históricos e não autorizam uma mudança de direção. O código e o banco existentes permanecem preservados.
- **Etapa concluída: revisão persistente de auditoria.** Ocorrências podem ser marcadas como revisadas ou reabertas com observação e histórico de eventos. O serviço valida empresa, lote confirmado e existência atual da ocorrência em transação; revisão não aprova uma conciliação nem elimina o apontamento.
- A migração `0005_revisoes_auditoria` foi aplicada primeiro em PostgreSQL local isolado e depois somente ao esquema `contaview_v2_staging`. No staging, RLS está ativa, `anon` e `authenticated` não têm SELECT, o papel restrito não tem UPDATE ou DELETE na tabela nem USAGE no esquema `public`, e revisão, reabertura e histórico foram confirmados com dados fictícios, inclusive após o ajuste final de limite de espera por bloqueio. O esquema v2 de produção não foi migrado.
- Validação: os testes de integração PostgreSQL local passaram, incluindo isolamento e bloqueio concorrente; 13 testes dirigidos de regras e interface passaram. A suíte v2 executou 41 testes: 32 aprovados e nove testes de integração ignorados nessa execução comum; os testes de integração foram executados separadamente no PostgreSQL local. Ao encerrar a suíte houve aviso de permissão na limpeza de diretório temporário do Windows, apesar do resultado dos testes e código de saída de sucesso.
- Uma conexão ociosa identificada como sendo do papel restrito de staging foi encerrada após bloqueio no pooler. O limite de cinco segundos reduz a espera por bloqueios, mas não resolve falhas de rede; a causa das interrupções anteriores permanece em observação. A aplicação Streamlit v2 ainda não foi publicada nem validada integralmente na nuvem para uso operacional.
- Histórico: a exportação para Excel foi autorizada e concluída localmente conforme o registro de 02/12/2026 acima.
- A confirmação da cópia criptografada do dump e do SHA-256 continua pendente; o dump e a cópia restaurada sem criptografia permanecem preservados.

## ContaView v2 — validação inicial em andamento (30/11/2026)

### Conferência inicial e nova validação do staging — 01/12/2026

- A verificação do mapeamento e do bloqueio de importação duplicada foi repetida duas vezes no staging e passou. A conexão funcionou nessas tentativas, mas a causa das interrupções anteriores não foi identificada; manter a estabilidade do pooler em observação.
- Implementada uma primeira conferência de lotes confirmados, isolada por empresa e importação: pareamento automático somente para correspondência única de data, centavos, histórico e filial; candidato único com histórico diferente ou vazio é apenas sugestão; múltiplos candidatos permanecem ambíguos. Na CAP anonimizada, foram identificadas 21 sugestões, sem aprovação automática.
- A auditoria sinaliza possíveis duplicidades, histórico vazio, lançamento sem par, par sugerido pendente, ambiguidade e valores atípicos. Os cálculos monetários usam centavos inteiros; valor atípico usa mais de três desvios-padrão para amostras de pelo menos dez linhas e é somente indicativo para revisão.
- O resultado é calculado na consulta e exibido na interface local. Sugestões únicas e escolhas explícitas em grupos com múltiplos candidatos podem ser confirmadas manualmente e são persistidas. Um par remanescente de grupo anteriormente ambíguo continua como sugestão até revisão. A revisão persistente das ocorrências e a exportação local foram concluídas conforme os registros acima; o teste da aplicação v2 publicada permanece pendente. A aplicação não está pronta para uso operacional.
- Migração `0004_revisoes_pares` aplicada primeiro ao PostgreSQL local e depois ao staging. RLS está ativa; `anon` e `authenticated` não têm SELECT; o usuário restrito continua sem USAGE no esquema antigo. Uma confirmação fictícia foi gravada e consultada no staging. No PostgreSQL local, sete testes passaram, incluindo isolamento por empresa e confirmações concorrentes; dez testes dirigidos passaram para regras e interface. A interface pede confirmação específica e as sugestões permanecem pendentes até essa ação.
- Ampliação posterior: teste com quatro candidatos fictícios no staging confirmou uma escolha manual e manteve o par restante como sugestão. O PostgreSQL local aprovou oito testes de integração, incluindo rejeição de escolha incompatível, reutilização indevida e validação por empresa. Os 12 testes dirigidos de interface e regras passaram.
- Histórico: a etapa de revisão persistente foi concluída conforme o registro vigente acima. A aplicação completa segue sem publicação de produção.
- Verificação: suíte v2 com 32 testes, seis de integração ignorados na execução comum; os seis testes PostgreSQL passaram separadamente. A leitura e a conferência de dois lançamentos fictícios de datas diferentes no staging confirmaram dois itens sem par. A primeira tentativa desse teste esperava incorretamente um par e falhou; a expectativa foi corrigida conforme as datas de origem e o teste passou. Nenhum dado real foi gravado no staging.

### Importação de planilhas — implementação e validação (01/12/2026)

- Implementado no v2 o fluxo de prévia e seleção de empresa, competência, origem, aba e linha de cabeçalho. As sugestões seguem quatro caminhos: conteúdo delimitado em célula, cabeçalho nomeado, análise posicional e similaridade. As sugestões exigem confirmação; a usuária pode ajustar os campos.
- Suportados valor/tipo ou colunas separadas de débito/crédito, datas condicionadas à competência e validação de centavos sem arredondamento silencioso. Linhas inválidas impedem a gravação; possíveis duplicidades somente passam com aceite explícito registrado no dado de origem. As células e a posição originais são preservadas.
- O mapeamento confirmado é reutilizado por empresa, origem informada e assinatura dos cabeçalhos. A gravação de empresa, competência, lote, lançamentos e mapeamento é transacional; a empresa precisa existir e uma importação já confirmada para a competência impede outra. Não há mesclagem nem substituição automática. Um índice parcial reforça a exclusividade em concorrência.
- A migração `0003_importacao` foi aplicada primeiro no PostgreSQL local e depois exclusivamente em `contaview_v2_staging`. No staging, foram confirmados RLS da tabela de mapeamentos, ausência de SELECT para `anon`, ausência de USAGE do papel de staging no esquema antigo e a existência de um lote fictício com dois lançamentos. Uma conexão foi encerrada durante o teste adicional de duplicidade; duas verificações posteriores passaram, conforme seção acima. A causa da instabilidade não foi identificada. A produção v2 não foi migrada.
- Aceite local: três planilhas CAP anonimizadas produziram 42 lançamentos cada, com débitos e créditos de 1.124.372 centavos por lado. Foram testados XLSX, CSV, XLS XML e XLS binário sintético, quatro caminhos de sugestão, datas, valores e duplicidade. Suíte v2: 26 testes, seis de integração ignorados na execução comum; os seis testes PostgreSQL passaram separadamente no banco local isolado. As três verificações anteriores de arquivos de aceite também passaram.
- Após a suíte acima, foram incluídos o ajuste manual de cabeçalho, aceite rastreável de duplicidades e tratamento de títulos repetidos sem perda de células. A verificação dirigida de prévia, arquivos de aceite e interface passou com 16 testes; os seis testes de integração PostgreSQL foram repetidos e passaram na versão final. A seleção automática é apenas uma sugestão de mapeamento: arquivos com vários blocos ou layouts não cobertos exigem revisão e podem permanecer pendentes.
- A aplicação v2 com importação não foi publicada no Streamlit Community Cloud. Não usar dados reais no staging. O teste da interface com o banco de staging e o comportamento do pooler ainda precisam de validação completa antes de considerar a etapa pronta para uso. O backup criptografado continua pendente de confirmação; as cópias não criptografadas permanecem preservadas.

### Acesso e prévia de planilhas — trabalho em andamento

- O usuário configurou o segredo restrito no Streamlit Community Cloud. O diagnóstico publicado conectou ao banco e confirmou o isolamento do esquema antigo, usando dados fictícios. A página de diagnóstico está no commit `cb7daa5` do repositório privado do aplicativo de teste.
- Implementado localmente o login com hash Argon2id, bloqueio persistente por 15 minutos após cinco falhas, sessões com expiração por oito horas de inatividade e saída que limpa o estado. A migração `0002_tentativas_login` foi aplicada primeiro ao PostgreSQL local e depois ao esquema `contaview_v2_staging`; o esquema de produção `contaview_v2` não foi migrado. RLS da tabela e ausência de SELECT para `anon` e `authenticated` foram verificados. Cinco testes de integração locais passaram, incluindo tentativas simultâneas; uma senha fictícia autenticou pela interface local usando o banco de staging. A interface do v2 ainda não foi publicada e não há senha real configurada para ela.
- O hash pode ser gerado interativamente com `.venv\\Scripts\\python.exe -m scripts.gerar_hash_senha_v2`, e deve ser armazenado apenas como `APP_SENHA_HASH` nos segredos do aplicativo correspondente. Não colocar senha ou hash no chat ou no repositório. A dependência `argon2-cffi==25.1.0` foi adicionada a `requirements.txt`.
- Verificações mais recentes: `python -m unittest discover -s tests -p '*v2*.py'` executou 19 testes, com 14 aprovados e cinco de integração ignorados por não receberem URL no processo. Os mesmos cinco testes de integração foram executados separadamente no PostgreSQL 17.11 local e passaram. Os testes de interface verificaram autenticação, indisponibilidade do banco e expiração; o teste com dados fictícios também percorreu a interface local e o banco de staging reais.
- A prévia inicial foi ampliada com gravação e reaproveitamento de mapeamento; o estado atual, os testes de XLS binário e as pendências estão registrados na seção de importação acima. Não usar dados reais no staging.
- Falhas temporárias de conexão do SQLAlchemy no pooler foram observadas; desativar a introspecção nativa de `hstore`, que não é usada pelo v2, permitiu nova validação local e migração/teste de staging. Monitorar recorrência. A validação do diagnóstico na nuvem não equivale a um teste da aplicação de login na nuvem.

### Staging compartilhado — decisão e verificação local (30/11/2026)

- O usuário proibiu projeto Supabase adicional e cobranças e autorizou continuar sem aguardar a confirmação da cópia criptografada. Foi criado o esquema `contaview_v2_staging` no projeto existente `ylxdlhthcocznmwajbfy`, com usuário PostgreSQL próprio `contaview_v2_staging_app` e somente uma empresa fictícia para testes. Nenhum projeto adicional foi criado.
- A migração Alembic `0001_base_v2` aceita explicitamente os destinos `contaview_v2` e `contaview_v2_staging` por tradução de esquema, incluindo a tabela de versão no destino; outros nomes são recusados. Foi aplicada primeiro no PostgreSQL 17.11 local, onde quatro testes passaram, e depois no esquema remoto de staging. O esquema de produção `contaview_v2` não foi criado nem migrado.
- Auditoria somente leitura do projeto existente constatou que `public` concede `USAGE` a `PUBLIC`, herdado por todo papel novo do PostgreSQL. Não foram encontradas concessões diretas de privilégios de tabela a `PUBLIC` nas tabelas do esquema `public`, nem funções `SECURITY DEFINER` executáveis por `PUBLIC` nos esquemas não internos consultados. A ausência de privilégios diretos de tabela não comprova inexistência de todos os caminhos de acesso aos dados, e `USAGE` herdado impede cumprir literalmente a exigência de que o usuário não tenha acesso ao esquema antigo. PostgreSQL não oferece uma negação individual que prevaleça sobre concessão a `PUBLIC`.
- Para impedir `USAGE` no esquema antigo pelo novo papel, as permissões de uso efetivas foram primeiro concedidas individualmente aos papéis existentes identificados, e a concessão a `PUBLIC` foi removida na mesma transação. Uma verificação transacional confirmou que esses papéis conservaram `USAGE`; papéis criados no futuro não o herdarão automaticamente e deverão receber concessão explícita quando necessário. O inventário anterior está em `temp/staging_v2_permissoes.json`. Esta verificação não substitui teste funcional completo das aplicações legadas.
- O usuário de staging autenticou pelo pooler nas portas 5432 e 6543; `has_schema_privilege` confirmou ausência de `USAGE` em `public` e presença no staging. `empresas`, `importacoes` e `lancamentos` têm RLS e política específica para o usuário de staging; `anon` e `authenticated` não têm SELECT nelas. `alembic_version` não tem RLS, mas não concede SELECT a esses papéis nem ao usuário de staging. O acesso pelo Streamlit Community Cloud ainda não foi verificado; não colocar dados reais nesse staging.
- O adaptador SQLAlchemy traduz o esquema lógico do v2 para o esquema de staging; a leitura da empresa fictícia passou com o papel restrito. A credencial de staging está em `.env.staging`, ignorada no Git e Docker; não publicar esse arquivo.
- O usuário informou ter salvo o segredo de staging. Em 30/11/2026, a página publicada `diagnostico_staging` foi aberta no Streamlit Community Cloud e o botão de verificação retornou “Conexão e isolamento do ambiente de testes confirmados.” O teste usa apenas dados fictícios e o papel restrito.
- A consulta preliminar encontrou 7 papéis com login e 17 sem login com `USAGE` efetivo em `public` sem concessão direta a eles; isso inclui possíveis concessões por associação a outros papéis e não identifica quais são usados pelos serviços. Uma revogação indiscriminada pode afetá-los.
- A cópia criptografada do dump e o respectivo SHA-256 ainda não foram confirmados. Não remover o dump ou a cópia local restaurada até confirmar a cópia criptografada e sua integridade; depois orientar a remoção das cópias não criptografadas, incluindo artefatos temporários associados.
- Acesso e prévia de planilhas foram iniciados e suas pendências estão discriminadas acima.

### Restauração parcial e staging — 30/11/2026

- Novo dump completo `temp/backups_v2/backup_completo_20261130T141313121201Z.dump`, gerado por `pg_dump` 17.11 a partir de uma fotografia transacional de produção em modo somente leitura. O manifesto JSON adjacente registra SHA-256 e a contagem de cada tabela de `public` na mesma fotografia usada pelo dump.
- PostgreSQL local 17.11, em banco separado: `pg_restore --exit-on-error --schema=public --no-owner --no-acl` concluiu sem erros. Das 33 tabelas de `public`, 33 foram restauradas e todas as contagens coincidiram, sem tabelas ausentes ou extras. Comparação detalhada: `temp/pg_v2_pxqledyr/comparacao.json`; o servidor foi desligado. Os três testes de integração locais também passaram.
- Esta validação abrange as tabelas e contagens do esquema `public` na fotografia do dump; não valida restauração de extensões e esquemas internos do Supabase, papéis, privilégios, RLS em operação nem igualdade posterior a alterações na produção. Não equivale à validação de recuperação integral da instância Supabase. O dump e o diretório do PostgreSQL local contêm dados potencialmente sensíveis e não foram criptografados por este procedimento.
- A tentativa anterior de criar projeto Supabase de staging foi bloqueada pela revisão automática por possível cobrança. O usuário posteriormente proibiu novo projeto e cobrança; foi usado o esquema de staging no projeto existente, conforme documentado acima.
- Não foi criado o esquema de produção `contaview_v2`; foi criado exclusivamente o esquema de staging no banco existente, conforme documentado acima. A coincidência das contagens não dispensa os demais controles de migração e implantação.

### Decisões e próxima etapa vigentes

- Em 30/11/2026, o usuário determinou isolar o v2 em esquema próprio `contaview_v2`, usar papéis restritos para aplicação e Assistente, criar backup novo do banco existente e validar restauração em outro banco antes de alterações em produção. As migrações Alembic serão restritas ao novo esquema e os testes de integração devem executar em PostgreSQL isolado.
- A versão do PostgreSQL remoto foi consultada somente em leitura: 17.6. O pacote PostgreSQL 17.11-5 foi obtido da EDB e seu SHA-256 corresponde ao publicado pelo fornecedor; a configuração local e a validação parcial do esquema `public` foram concluídas conforme evidências acima.
- A primeira migração Alembic e um repositório inicial em `contaview_v2/` foram testados em PostgreSQL 17.11 local, em banco dedicado e vazio: três testes passaram, cobrindo persistência, isolamento por empresa, JSON original, tipo `BIGINT`, duplicidade, concorrência e um papel de leitura sintético sem escrita ou acesso à tabela legada sintética. Nenhuma migração foi aplicada em produção. A migração só usa o esquema `contaview_v2`; o esquema e os papéis de produção ainda não foram criados nem auditados.
- O dump anterior `temp/backups_v2/backup_completo_20261130T135753309409Z.dump` teve uma tentativa de restauração completa interrompida pela ausência da extensão `supabase_vault` no PostgreSQL padrão. A validação posterior de `public` usou um novo dump e está documentada acima; não comprova a recuperação integral dos componentes Supabase.
- `.gitignore` e `.dockerignore` protegem `.env.*`, segredos Streamlit, metadados locais Supabase e dumps; o comportamento do `.gitignore` foi conferido em repositório temporário. Uma busca direcionada por padrões comuns de chaves não equivale a uma auditoria completa de segredos.

- O usuário autorizou usar o projeto Supabase existente `ylxdlhthcocznmwajbfy`, com as alterações necessárias; alterações no banco de produção continuam condicionadas a backup novo confirmado, testes isolados, deploy controlado e verificação de RLS.
- O acesso será pelo aplicativo privado do Streamlit Community Cloud e convite à conta Google da contadora, como no teste. Posteriormente, o usuário solicitou também login com hash; sua implementação local e pendências estão registradas acima. Não expor a aplicação sem a camada privada da nuvem; execução local não equivale à autenticação da nuvem.
- As chaves de IA serão fornecidas pelo usuário no `.env` local. Em produção elas devem ser configuradas como segredos do Streamlit; `.env` não é publicado automaticamente.
- Etapa 0: acesso, envio e download confirmados; arquivo Excel gerado foi validado nesta máquina. Os arquivos de aceite foram aceitos pelo usuário. O acesso aos modelos ainda depende das chaves e de testes posteriores.
- **Etapa 1 em andamento:** base e contratos do v2, em `contaview_v2/`, sem remover o legado. O repositório, as migrações isoladas, os testes em PostgreSQL e o backup parcial foram desenvolvidos ou verificados conforme evidências acima. O fluxo contábil completo, a confirmação do backup criptografado e a publicação controlada da aplicação permanecem pendentes; não considerar a etapa concluída.
- Evidência inicial em 30/11/2026: 12 testes locais de contratos, arquivos de aceite e conciliação/auditoria passaram; a tela inicial foi carregada pela API local do Streamlit e retornou `ready`. Nada foi publicado nem gravado no Supabase pelo v2. Os utilitários `pg_dump` e `pg_restore` não foram encontrados na instalação local verificada; o backup anterior não substitui o backup novo exigido antes de migrações em produção.

O usuário determinou seguir `C:\Users\User\Downloads\ARQUITETURA_ContaView_v2.md`, versão 2.2, como direção do ContaView v2: Python e Streamlit, aplicação privada, PostgreSQL no Supabase, login e trabalho persistente. Esta direção substitui a proposta anterior de manter dados somente na sessão. A aplicação Django, o Reflex, os backups e o banco existente permanecem preservados; nenhum corte ou migração está autorizado por este registro.

- Etapa 0: o aplicativo de teste privado foi publicado e a imagem fornecida em 30/11/2026 comprova acesso e recebimento de arquivo no computador da contadora. O usuário confirmou que `teste_contaview.xlsx` foi baixado por ela; o arquivo recebido foi lido com sucesso e contém o resultado esperado para o envio mostrado na imagem. Sua abertura no Excel no computador dela não foi confirmada.
- Em 30/11/2026, o usuário autorizou o envio de dados reais para os serviços em nuvem previstos. Ainda é necessário conferir os termos, a retenção, o acesso e a configuração das contas antes de usá-los no novo fluxo. A imagem mostra o envio de uma planilha cujo nome pode indicar dados reais; o aplicativo de teste recebe o arquivo na memória do servidor Streamlit e não o grava intencionalmente em disco ou banco.
- Repositório privado do aplicativo de teste criado. A existência de um Supabase anterior não confirma sua adequação ou autorização para alterações do v2; não criar, alterar ou migrar recursos de produção sem a preparação e os controles exigidos.
- Fallback proposto: `gpt-6-luna`, substituto recomendado pela OpenAI para `gpt-4o-mini`; confirmar disponibilidade da conta e validar chamadas de ferramentas e casos de teste antes do uso. Nenhuma configuração de produção foi alterada.
- A etapa 0 permanece aberta para verificação dos recursos e configurações necessários. O planejamento e os documentos antigos abaixo permanecem como histórico até serem reconciliados com a arquitetura v2.

Este arquivo é o ponto de retomada do projeto. Atualize-o ao encerrar qualquer etapa de `etapas.md`.

## Estado histórico da aplicação Django

**Etapa concluída:** Etapa 12 — Assistente com consultas agregadas e rastreáveis.

**Etapa em andamento:** Etapa 13 — produção e corte.

**Situação da aplicação nova:** todas as etapas de produto originais foram concluídas e validadas localmente: acesso, contexto, Trabalho, Entradas, Conferência, Conciliação, Auditoria, Entregas, Automações e Assistente. O Django está publicado na Railway. O corte ainda exige aceite humano do ciclo CAP; em paralelo, iniciou-se a Fase 1 técnica do Plano ContaView 3.1.

**Situação do código legado:** a aplicação Reflex continua publicada como referência temporária e permanece congelada.

**Último deploy conhecido do legado:** aplicação Reflex em execução, mas com falhas de conexão de estado no navegador e acesso direto a rotas internas incompleto.

**Banco:** PostgreSQL do Supabase continua sendo a base de produção. Não trocar por SQLite.

**Dados:** o dump nativo de 03/10/2026 permanece preservado e validado por `pg_restore`. As dez migrações Django do núcleo foram aplicadas; as tabelas novas foram confirmadas com RLS por consulta somente leitura.

**Produção:** o projeto Railway `ContaView`, serviço `contaview-web` e domínio HTTPS `https://contaview-web-production.up.railway.app` estão ativos. O deploy controlado `52fb45b4-03cd-439e-9665-41412bcfca61` está `SUCCESS`; `/saude/` confirmou aplicação e banco disponíveis, e `/acesso/` respondeu com sucesso. A conexão de produção usa o pool de sessão IPv4 do Supabase.

## O que já está documentado

- Acesso exclusivamente pelo navegador.
- Django + HTML + Tailwind + HTMX como arquitetura alvo.
- Supabase PostgreSQL mantido.
- Reflex congelado como legado durante a transição.
- Fluxos Trabalho, Entradas, Conferência, Entregas e Assistente.
- Importador genérico para OFX, XLSX, XLS e CSV.
- Mapeamento confirmado reaproveitável por origem.
- Automação separada entre ações automáticas, sugestões e decisões manuais.
- Critérios de aceite e regra de aprovação entre etapas.

## Artefato visual adicional

- Mockup navegável criado em `mockups/interface_nova.html`.
- O mockup representa a interface alvo para navegador: Trabalho, Entradas, Conferência, Entregas e Assistente.
- A página é somente visual e não está ligada ao banco, à autenticação ou aos fluxos Django/HTMX.
- A paleta usa fundo mineral, grafite e cobre, com foco em tarefas pendentes e no fluxo da competência.

## Próxima etapa histórica do Django — não vigente

**Etapa 13 — Produção e corte.**

### Pendências para encerrar a Etapa 13

1. Configurar no GitHub o segredo `RAILWAY_TOKEN` e a variável `RAILWAY_DEPLOY_ENABLED=true`; validar o workflow de testes e deploy automático.
2. Executar, com aceite humano, o ciclo CAP completo: entrada, conferência, aprovação, conciliação, auditoria, relatório e exportação.
3. Manter o Reflex como fallback até o aceite do ciclo real. A desativação do legado só ocorre depois desse aceite.

## Plano ContaView 3.1 - execucao em andamento

**Fase tecnica concluida:** Fase 2 - Classificacao contabil assistida, em 14/10/2026. A Fase 1 foi revalidada no mesmo dia com um segundo CSV real da contadora.

**Proxima fase autorizavel:** Fase 3 - Revisao por excecao e aprovacao. Nao iniciar sem autorizacao explicita da usuaria.

### Implementado na Fase 2

- Nova rota autenticada `/classificacoes/`, limitada a empresa e competencia validadas na sessao.
- Regras confirmadas por empresa com conta bancaria opcional, criterios por descricao, favorecido, documento, tipo de operacao, D/C, faixa de valor, prioridade e vigencia.
- Sugestoes de conta, historico, centro de custo e D/C sao deterministicas. O servico apenas retorna sugestao: nao altera linhas, nao cria lancamentos e nao aprova lotes.
- Regra somente com `PIX`, criterios desconhecidos, valores invalidos, vigencias incoerentes, nomes repetidos e regras ativas duplicadas sao bloqueados.
- Regras na mesma prioridade viram conflito explicito. Regra desativada ou em revisao nao produz sugestao.
- Gestao ativa, em revisao e desativada; historico imutavel de criacao e alteracoes; edicao nao reativa regra desativada de forma implicita; metricas de uso e amostragem.
- A origem `contabil_estruturado`, como o XLSX CAP, continua somente no fluxo de validacao, rastreabilidade e exportacao.
- Migracao `0011_regras_classificacao_contabil` preparada para `django_regras_classificacao_contabil` e `django_historicos_regras_classificacao`, com RLS para PostgreSQL.

### Evidencias da Fase 2

- `npm run build`: Tailwind e HTMX recompilados.
- `python web/manage.py test nucleo nucleo.test_classificacao --settings=configuracao.settings.teste`: 85 testes Django aprovados, incluindo nove cenarios de classificacao.
- `python -m unittest discover -s tests -p "test_*.py"`: 32 testes legados aprovados.
- `python web/manage.py check --settings=configuracao.settings.teste`: sem problemas.
- `python web/manage.py makemigrations --check --dry-run --settings=configuracao.settings.teste`: sem alteracoes pendentes.
- `python web/manage.py migrate --plan --settings=configuracao.settings.teste`: plano inclui a 0011 sem aplicar migracao.
- `git diff --check`: aprovado.
- Evidencia completa: `docs/aceitacao_fase2_classificacao.md`.

### Seguranca e producao

- A migracao `0011` **nao foi aplicada em producao** e nao houve deploy Railway nesta fase.
- Antes de aplicar em producao: backup novo validado, testes isolados, verificacao de RLS por consulta somente leitura e deploy controlado. O dump de 03/10/2026 segue preservado; uma nova geracao depende de `pg_dump` neste computador.

### Nova evidencia de entrada CSV (14/10/2026)

- O arquivo privado `PIS e COFINS 09 2026.csv` foi lido localmente, sem copia para o repositorio: codificacao CP1252, separador `;`, sem cabecalho e sete campos posicionais.
- O leitor da aplicacao, com `linha_cabecalho=0`, preservou as 30 linhas, incluindo a primeira e a ultima, e criou `Coluna 1` a `Coluna 7` para o mapeamento confirmado.
- O mapeamento posicional de data, conta contabil, valor, D/C, historico e filial preparou as 30 linhas sem pendencias. Os 12 valores preenchidos no setimo campo permaneceram em `dados_brutos`, sem descarte ou inferencia.
- Ele contem 18 debitos e 12 creditos, com R$ 92.096,73 em cada lado e diferenca de R$ 0,00. Portanto e uma origem `contabil_estruturado`, nao uma fonte transacional para classificacao.
- CSV e XLSX passam a ser os formatos prioritarios. OFX continua suportado como opcional, mas nao e requisito nem dependencia do fluxo da contadora.

### Fase 1 revalidada com CSV real

- O defeito de leitura que confundia a virgula decimal com delimitador foi corrigido em `contaview/logic/parsers.py` no commit `2e66f69`.
- O teste de regressao agora cobre CSV sem cabecalho, com `;`, valor decimal brasileiro, partidas D/C e campo adicional preservado. Ele usa somente dados sinteticos.
- A validacao do arquivo privado foi somente leitura e memoria local: nao criou lote, perfil, mapeamento nem escrita no banco.

### Pendencias operacionais que continuam abertas

1. Validar mais CSVs reais ou anonimizados, inclusive uma planilha suja. Os CSV e XLSX contabeis estruturados de referencia ja foram lidos com sucesso. OFX so sera tratado se alguma origem vier nesse formato.
2. Obter razao historico classificado para criar regras iniciais e medir qualidade das sugestoes.
3. Confirmar origem do arquivo de referencia, produto e versao do Senior, homologacao e procedimento de reversao. Datas e historico foram confirmados como intencionais; o layout e aceito pelo Senior e pelo eSolution.
4. Obter autorizacao da empresa, politica de retencao, backup e recuperacao antes de dados reais.
5. Cronometrar competencia manual para definir metas de reducao de tempo e classificacao por regra.

### Proximo trabalho tecnico

A Fase 3 integrara sugestoes as linhas transacionais com revisao explicita, aplicacao individual e em lote, amostragem e bloqueio de aprovacao enquanto houver pendencias. Ela nao deve alterar a origem contabil estruturada nem iniciar exportacao ao Senior/eSolution.

### Evidências desta retomada

- `web/manage.py test nucleo.tests_entradas nucleo.tests_automacoes --settings=configuracao.settings.teste`: 20 testes aprovados.
- `web/manage.py test --settings=configuracao.settings.teste`: 31 testes Django aprovados.
- `python -m unittest discover -s tests -p "test_*.py"`: 32 testes legados aprovados.
- `npm run build` em `web/`: Tailwind e HTMX compilados com sucesso.
- O dump nativo de 03/10/2026 continua preservado e validado por `pg_restore`. Uma nova geração depende da instalação de `pg_dump` neste computador.
- Deploy Railway `52fb45b4-03cd-439e-9665-41412bcfca61` concluído com `SUCCESS`; as rotas públicas `/saude/` e `/acesso/` retornaram HTTP 200.
- O pré-deploy executou `python web/manage.py migrate --noinput`; a migração `0010_origem_ofx_e_mapeamentos` permaneceu sem pendências.
- A configuração está em `.railway/railway.ts`, preserva variáveis sigilosas, fixa a porta `8000`, usa o health check de aplicação `/saude/aplicacao/` e executa migrações no pré-deploy. O Dockerfile respeita `PORT`.
- Um XLSX de referência foi inspecionado localmente, sem ser copiado ao repositório: o leitor expandiu a coluna única separada por `;`, identificou cabeçalho na linha 1 e leu 42 linhas sem mapeamento manual. A fonte é contábil estruturada, com 21 partidas, débitos e créditos de R$ 11.243,72 e diferença de R$ 0,00.
- A contadora confirmou que as datas e o histórico do XLSX de referência são intencionais e que o layout é aceito pelo Senior e pelo eSolution. Para essa origem, o perfil deve ser `contabil_estruturado` com competência `ampliada`; a inversão D/C de uma partida permanece válida, desde que o par feche.
- `web/manage.py check --settings=configuracao.settings.teste`: sem problemas.
- `web/manage.py makemigrations --check --dry-run --settings=configuracao.settings.teste`: sem alterações pendentes.

### Falta para aceitar a Fase 1

1. Gerar novo dump nativo assim que `pg_dump` estiver disponível; o dump validado de 03/10/2026 permanece como referência de recuperação.
2. Validar mais CSVs ou XLSX reais ou anonimizados, inclusive uma planilha suja. O CSV e o XLSX contábeis estruturados de referência já foram lidos e preparados com sucesso; OFX é opcional.
3. Confirmar a origem do arquivo de referência, produto e versão do Senior, ambiente de homologação e procedimento de reversão. As datas e o histórico foram confirmados como intencionais; o mesmo layout é aceito pelo Senior e pelo eSolution.
4. Definir a fonte de conciliação independente quando esse fluxo for iniciado. Saldo inicial de OFX só será tratado se uma origem vier nesse formato.
5. Obter autorização da empresa, política de retenção e recuperação antes de dados reais.
6. Cronometrar uma competência manual para definir as metas numéricas.

### Próximo trabalho técnico

A fundação técnica da Fase 1 está concluída. A fase permanece aberta para validação com arquivos reais ou anonimizados e para as definições operacionais listadas acima; não iniciar a Fase 2 sem autorização explícita.

### Evidências da Etapa 1 concluída

- Inventário somente leitura do PostgreSQL em `docs/inventario_etapa1.md`.
- Catálogo dos módulos reutilizáveis em `docs/catalogo_logic_etapa1.md`.
- Base de aceitação e resultados CAP em `docs/aceitacao_etapa1.md`.
- Dump nativo local `temp/etapa1/backup_public.dump`, SHA-256 `1690190f89517154ea032757cde2f170344d465218d09871ca7770299fd96b0c`.
- Restauração e comparação aprovadas em `docs/verificacao_backup_etapa1.md`.
- Três fixtures anonimizadas e versionadas em `tests/fixtures/aceitacao/`.
- Três testes de aceitação executados com sucesso usando `unittest`.
- Dark mode disponível no mockup em `mockups/interface_nova.html`.

### Evidências da Etapa 2 concluída

- Aplicação Django criada em `web/`, sem remover o Reflex legado.
- Configurações separadas para desenvolvimento, produção, testes e coleta de estáticos.
- Tailwind 4.3.0 compilado e HTMX 2.0.11 servido localmente.
- Layout responsivo com sidebar, cabeçalho, conteúdo, mensagens, dark mode e páginas de erro.
- `/saude/aplicacao/` e `/saude/` testados; o segundo diferencia banco disponível de indisponível.
- Logs JSON correlacionados por `X-Request-ID`.
- Dockerfile com Gunicorn e WhiteNoise criado; construção local pendente porque este computador não possui Docker.
- 10 testes Django e 30 testes legados aprovados.
- Teste HTTP aprovou página inicial, rota interna, erro 404, CSS, HTMX, JavaScript e conexão PostgreSQL.
- Evidência detalhada em `docs/aceitacao_etapa2.md`.
- Nenhuma migração, DDL ou escrita foi feita no banco de produção.

### Evidências da Etapa 3 concluída

- Login e logout implementados com autenticação e sessão nativas do Django.
- Rotas operacionais protegidas por padrão; login e diagnósticos são exceções explícitas.
- Cookies, expiração de sessão, CSRF e destinos de redirecionamento protegidos.
- Limite de tentativas persistente com chave HMAC, sem endereço ou usuário brutos no banco.
- Comando `criar_usuario_inicial` recebe a senha por prompt seguro ou variável temporária.
- Empresa ativa e competência são validadas no servidor e armazenadas na sessão.
- Duas sessões simultâneas mantêm contextos independentes.
- Migrações para autenticação, sessão, limitador e proteção RLS foram preparadas, mas não aplicadas em produção.
- 24 testes Django aprovados no banco SQLite isolado.
- Evidência detalhada em `docs/aceitacao_etapa3.md`.
- Nenhuma migração, DDL, criação de usuário ou escrita foi feita no banco de produção.

### Evidências da Etapa 4 concluída

- Tela Trabalho reconstruída como fila operacional da empresa e competência selecionadas.
- Início explícito e idempotente de competência por `POST` com CSRF.
- Checklist recorrente para documentos, conferência, divergências e entrega.
- Seis estados persistidos: aguardando, recebido, em conferência, com divergência, revisado e entregue.
- Próxima ação definida por regras determinísticas.
- Métricas alimentadas por lotes, linhas preparadas, conciliações, ocorrências e checklist.
- Alertas apontam para a área e o identificador do registro responsável.
- Alternância rápida entre competências abertas com revalidação no servidor.
- Constraints, índices e proteção RLS preparados para as duas tabelas novas.
- 35 testes Django, 30 testes legados e consulta somente leitura no PostgreSQL real aprovados.
- Evidência detalhada em `docs/aceitacao_etapa4.md`.
- Nenhuma migração, DDL ou escrita foi feita no banco de produção.

### Evidências da Etapa 5 concluída

- Upload múltiplo de XLSX, XLS e CSV implementado em `/entradas/`.
- Validação de 20 MB, 30.000 linhas por aba, assinatura do conteúdo e expansão de XLSX.
- Hash SHA-256 consultado antes da criação do lote e também protegido no fluxo final.
- Seleção de aba, cabeçalho e tipo com prévia das linhas originais.
- Mapeamento manual e sugestão local; IA disponível somente quando data e valor não forem encontrados.
- Modelos de mapeamento confirmados persistidos por empresa, estrutura e tipo.
- A CAP anonimizada gera 42 linhas e preserva todas as colunas em `dados_brutos`.
- Migração das tabelas temporárias e de modelos preparada com constraints, índices, RLS e revogação de `anon` e `authenticated`.
- 46 testes Django e 30 testes legados aprovados.
- Consulta somente leitura confirmou as tabelas de preparação existentes e RLS ativa no PostgreSQL real.
- Evidência detalhada em `docs/aceitacao_etapa5.md`.
- Nenhuma migração, DDL ou escrita foi feita no banco de produção.

### Ações da próxima etapa

1. Exibir linhas prontas, pendentes e ignoradas do lote.
2. Permitir correção de data, valor, tipo, conta e filial.
3. Implementar edição em lote e colagem controlada.
4. Mostrar totais de débito e crédito.
5. Exigir a resolução de pendências antes da aprovação.
6. Validar empresa e competência dentro da transação.
7. Exigir confirmação explícita para substituir uma competência existente.
8. Gravar `sequencial_lote`, histórico e estado final de forma atômica.
9. Permitir reabrir ou cancelar uma preparação ainda não aprovada.

### Condição para iniciar

A Etapa 6 ainda não foi autorizada. Não iniciá-la antes da autorização do usuário.

## Regra para continuar em outro local

O próximo agente deve ler, nesta ordem:

1. `AGENTS.md`
2. `README.md`
3. `etapas.md`
4. `faltando.md`
5. `docs/DESIGN_SYSTEM.md`

Depois deve executar somente a próxima etapa indicada aqui. Ao concluir, atualizar este arquivo antes de pedir autorização para avançar.

## Registro de etapas

| Etapa | Estado | Evidência |
|---:|---|---|
| 0 | Concluída | Documentação e decisão arquitetural atualizadas |
| 1 | Concluída | Inventário, dump restaurado, comparação aprovada e três fixtures anonimizadas |
| 2 | Concluída | Django, interface, diagnósticos, logs, ativos e contêiner documentados |
| 3 | Concluída | Login, sessão, CSRF, limitação de tentativas e contexto validados em 24 testes isolados |
| 4 | Concluída | Fila operacional, checklist recorrente, próxima ação e 35 testes Django aprovados |
| 5 | Concluída | Upload, inspeção, prévia, mapeamento, hash e 46 testes Django aprovados |
| 6 | Concluída | Conferência, correção e aprovação atômica do lote validadas localmente |
| 7 | Concluída | Assistente controlado com conversa, saneamento e limites de contexto |
| 8 | Concluída | Conciliação determinística e revisões humanas validadas localmente |
| 9 | Concluída | Auditoria operacional, trilha e resolução de ocorrências validadas localmente |
| 10 | Concluída | Entregas, relatórios, perfis e registro de geração validados localmente |
| 11 | Concluída | Automações recorrentes, lembretes, perfis de origem e fila local validados |
| 12 | Concluída | Assistente com agregados, fontes e rastreabilidade local validados |
| 13 | Em andamento | Backup, Railway, variáveis e deploy inicial concluídos; validação pública pendente |

## Atualização da Etapa 6

Etapa 6 concluída. A tela de Conferência agora carrega o lote da empresa e competência selecionadas, permite editar linhas individualmente ou em lote, apresenta totais, bloqueia aprovação com pendências, solicita confirmação para substituir competência existente e permite cancelar ou reabrir preparação. Foram aprovados 48 testes Django, 30 testes legados, verificação de sintaxe e compilação Tailwind. A próxima etapa é a Etapa 7, Assistente controlado, aguardando autorização.

## Atualização da Etapa 7

Etapa 7 concluída. O Assistente agora possui conversas persistidas, exclusão limitada à sessão autenticada, histórico controlado, bloqueio de consultas fora da empresa e competência atuais, remoção de identificadores e registros nominais antes do envio à IA e tratamento de indisponibilidade. Foram adicionados 2 testes específicos. A próxima etapa é a Etapa 8, Conciliação, aguardando autorização.

## Atualização da Etapa 8

Etapa 8 concluída. A Conciliação compara um extrato aos lançamentos aprovados ou a outro lote da empresa e competência atuais com regras determinísticas, mostra pares exatos, candidatos, divergências e linhas sem correspondência, e registra decisões humanas com justificativa. O resumo da competência é substituído ao reexecutar, sem duplicação. A migração `0005_revisoes_conciliacao.py` está pronta, com RLS e revogação de acesso público, mas não foi aplicada em produção. Foram aprovados 53 testes Django e 31 testes legados. A próxima etapa é a Etapa 9, Auditoria operacional, aguardando autorização.

## Atualização da Etapa 9

Etapa 9 concluída. A Auditoria executa regras determinísticas, preserva vínculos aos lançamentos novos, mostra registros antigos sem vínculo para revisão humana, permite resolver ou reabrir com usuário, data e justificativa, exibe a trilha de alterações e exporta exceções sem colunas técnicas. A migração `0006_auditoria_operacional.py` prepara triggers, RLS e estados de resolução, mas não foi aplicada em produção. Foram aprovados 55 testes Django e 31 testes legados. A próxima etapa é a Etapa 10, Entregas e relatórios, aguardando autorização.

## Atualização da Etapa 10

Etapa 10 concluída em ambiente local. A rota `/entregas/` gera balancete com saldo anterior, débitos, créditos e saldo final, DRE baseada em classificações de prefixo confirmadas pela contadora e exportações de lançamentos por perfil genérico ou personalizado. PDF e Excel excluem colunas técnicas; cada geração preserva empresa, competência, parâmetros, versão de cálculo, usuária e horário. A migração `0007_entregas_relatorios.py` cria as tabelas locais, ativa RLS no PostgreSQL e revoga acesso dos papéis públicos, mas não foi aplicada em produção. Os resultados finais dos testes e verificações desta etapa ficam registrados em `docs/aceitacao_etapa10.md`. A próxima etapa é a Etapa 11, Automações recorrentes, aguardando autorização.

## Atualização da Etapa 11

Etapa 11 concluída em ambiente local. A rota `/automacoes/` configura documentos esperados, prazos e perfis de origem por empresa; a abertura de uma competência copia os documentos ativos para o checklist sem duplicar itens. Os lembretes internos e a fila de processamento exibem pendências, estado e tentativas. Cada arquivo aceito cria uma tarefa concluída de inspeção; uma falha pode ser reexecutada no mesmo contexto, até três vezes. Pastas e e-mail externos permanecem intencionalmente desconectados até que existam credenciais, permissões e autorização específica. A migração `0008_automacoes_recorrentes.py` prepara tabelas, RLS e bloqueio de papéis públicos, mas não foi aplicada em produção. Os resultados finais das verificações desta etapa ficam em `docs/aceitacao_etapa11.md`. A próxima etapa é a Etapa 12, Assistente, aguardando autorização.

## Atualização da Etapa 12

Etapa 12 concluída em ambiente local. O Assistente passou a receber somente um resumo agregado, calculado no servidor, de lançamentos aprovados, conciliação, auditoria, checklist e automações da empresa e competência validadas. Nenhuma ferramenta de banco é exposta ao modelo. A tela mostra as fontes que sustentam cada resposta; pergunta saneada, filtros, resposta e fontes ficam registrados em `django_registros_consultas_assistente`. CPFs, CNPJs, e-mails e referências nominais de terceiros são ocultados antes de persistir ou enviar conteúdo à IA. Perguntas de valor sem dados retornam ausência de informação sem chamar o modelo ou estimar números. A migração `0009_registros_consultas_assistente.py` prepara tabela, constraints, índice, RLS e revogação de papéis públicos, mas não foi aplicada em produção. Foram aprovados 70 testes Django e 31 testes legados; a evidência detalhada está em `docs/aceitacao_etapa12.md`. A próxima etapa é a Etapa 13, Corte e implantação, aguardando autorização.

## Atualização da Etapa 13

Etapa 13 iniciada em 03/10/2026. Foi criado o projeto Railway `ContaView`, com o serviço `contaview-web` e domínio HTTPS público. O serviço usa Dockerfile, Gunicorn e variáveis Django configuradas sem registrar segredos no repositório ou terminal. Foi produzido um dump nativo do schema `public` antes do corte e ele foi validado por `pg_restore`.

A Railway não alcançava a conexão direta IPv6 do Supabase. A variável `DATABASE_URL` do serviço foi alterada para o pool de sessão IPv4 e validada por consulta de leitura. As migrações foram aplicadas uma única vez depois do backup; a verificação `scripts/verificar_corte_producao.py` confirmou as 9 migrações do núcleo e 14 tabelas com RLS. A conta administrativa inicial foi criada sem expor credenciais. O deploy `b4586a13-1c63-4264-803f-3f587e022c80` terminou com `SUCCESS`. Os smoke tests públicos confirmaram `/saude/` com banco disponível, formulário de acesso, login, rota protegida, redirecionamento de contexto, logout e bloqueio pós-saída. Os logs Railway registraram os IDs de requisição, por exemplo `d0150bf2-aa98-42cd-ac4c-b041ebea570d` para o login e `6291313f-b293-41ac-b1b5-c16b5ac11574` para a saída bem-sucedida.

O arquivo `railway.json`, o workflow `.github/workflows/validar_e_implantar.yml`, o procedimento `docs/corte_producao.md` e os scripts de backup, configuração e smoke test foram preparados, commitados e enviados ao GitHub no commit `47c3eae`. O workflow aplica migrações de forma explícita antes do deploy e aponta para o projeto e serviço Railway corretos. Ainda falta cadastrar a credencial de deploy no GitHub, executar o ciclo CAP completo com aceite humano e somente depois decidir a retirada do Reflex como fallback.

### Correção do Assistente em produção

Em 06/10/2026 a abertura de `/assistente/` falhava no contêiner, embora `/saude/` confirmasse o banco pelo Django. Os logs identificaram que a camada legada de SQLAlchemy tentava carregar o driver padrão ausente no ambiente publicado. A conexão foi padronizada explicitamente em `psycopg` 3, declarado em `requirements.txt`; para o pool do Supabase, cada worker usa `NullPool`, evitando a criação de um segundo pool de conexões ociosas.

A view do Assistente também passou a tratar falhas transitórias da camada legada sem retornar HTTP 500. O teste `web/nucleo/tests_resiliencia_assistente.py` valida essa resposta controlada. O script `scripts/smoke_assistente_publico.py` executa login temporário, seleciona contexto, envia uma pergunta genérica sem dados contábeis e remove a conversa ao final.

Evidências: 31 testes Django e 31 testes legados aprovados; conexão legada local com `psycopg` aprovada; deploy Railway `e75a909f-738a-4401-86d8-23c20f65c743` com status `SUCCESS`; smoke público do Assistente aprovado e `/saude/` confirmou aplicação e banco disponíveis. As alterações estão nos commits `31b0e27` e `95f3c22`.

### Refinamento visual durante a Etapa 13

Em 06/10/2026, as telas operacionais receberam ajustes de hierarquia e leitura sem alterar regras contábeis, dados ou migrações. O Assistente passou a exibir o campo de pergunta logo após o aviso de privacidade, com rótulo, foco visível e altura adequada. A tela de Entregas ganhou grades responsivas que preservam os campos e os botões de salvamento, contraste maior nas ações e textos auxiliares mais legíveis.

Na Auditoria, as ações agora têm estilos primário e secundário consistentes; os indicadores são cards de prioridade; ocorrências são delimitadas; severidade e tipos são apresentados em linguagem natural, incluindo `VALOR_ANOMALO` como “Valor anômalo”; o campo de justificativa ganhou rótulo e foco; os plurais são tratados corretamente; e o histórico vazio deixou de mostrar mensagem de migração. Os códigos internos continuam preservados para regras e exportação. A Conciliação passou a separar a escolha de fontes da ação principal, exibir uma área inicial que explica onde os resultados aparecerão e organizar os indicadores após a execução. Os `selects` recebem estilo consistente no estado fechado; a lista aberta continua nativa por acessibilidade e compatibilidade entre navegadores. Na tela de Conciliação, o contexto repetido no cabeçalho fica oculto apenas em desktop, pois já está acessível na barra lateral; em tela móvel ele permanece visível.

Evidências: `manage.py test --settings=configuracao.settings.teste` com 31 testes aprovados; `unittest discover -s tests -p "test_*.py"` com 31 testes aprovados; `manage.py check` sem problemas; Tailwind recompilado; e `git diff --check` aprovado. O commit `c59a804` foi enviado ao GitHub e publicado na Railway pelo deploy `525c3205-3bb2-4a34-b093-d23e6ab3fbab`, em estado `SUCCESS`. O smoke público do Assistente foi aprovado, incluindo login temporário, consulta controlada e limpeza da conversa; `/saude/` retornou aplicação e banco disponíveis. Ainda faltam cadastrar a credencial de deploy no GitHub, executar o ciclo CAP completo com aceite humano e decidir sobre a retirada do Reflex como fallback.
