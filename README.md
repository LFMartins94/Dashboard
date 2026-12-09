# ContaView

Ferramenta contábil acessada pelo navegador para apoiar a importação, a conferência, a conciliação e a auditoria de lançamentos. O ContaView auxilia o trabalho da contadora; não substitui o sistema contábil oficial nem a revisão profissional.

## Arquitetura vigente

O ContaView v2 usa Python, Streamlit e PostgreSQL no Supabase. O processamento e as consultas ao banco acontecem no servidor; as credenciais não são enviadas ao navegador. O acesso de teste na nuvem é privado, com conta Google autorizada e login adicional da aplicação.

O banco de staging usa o esquema `contaview_v2_staging` e exclusivamente dados fictícios. As informações de trabalho são persistidas no banco, não apenas na sessão do navegador. O Assistente usa uma conexão própria somente leitura. A aplicação v2 completa ainda está em validação e não está liberada para uso operacional com dados reais.

As implementações Reflex em `contaview/` e Django em `web/` são anteriores e permanecem preservadas. Parte da lógica Python existente é reutilizada pelo v2. O plano Django em `etapas.md` e documentos de aceite anteriores são históricos; o ponto vigente de retomada está em `faltando.md`.

## Funcionalidades do v2

- **Importação:** XLSX, XLS e CSV, com prévia, quatro métodos de sugestão em cascata, verificação de datas e confirmação de mapeamento. O mapeamento é reaproveitado por empresa, origem e estrutura. A importação preserva origem e valores originais e não mescla competências automaticamente.
- **Conciliação:** pares inequívocos podem ser identificados automaticamente; sugestões e candidatos ambíguos exigem decisão da usuária. Confirmações manuais ficam registradas.
- **Auditoria:** possíveis duplicidades, históricos vazios, lançamentos sem par, sugestões pendentes, ambiguidades e valores atípicos são indicativos para conferência. Ocorrências podem ser revisadas ou reabertas, com histórico.
- **Excel:** relatório em memória com resumo, lançamentos, conciliação e ocorrências atuais de um lote confirmado. A exportação evita colunas técnicas e trata textos como valores literais.
- **Assistente:** três perguntas selecionáveis sobre totais, conciliação e auditoria. As ferramentas são somente leitura e recebem o contexto validado no servidor. O modelo recebe agregados, sem históricos, documentos ou nomes de terceiros. Perguntas livres e conversas persistentes ainda não estão implementadas.

Automação, sugestão e decisão manual são distintas. A IA não aprova lotes, confirma conciliações ambíguas nem grava lançamentos.

## Organização

```text
contaview_v2/
  adaptadores/      Conexões, tabelas e repositórios PostgreSQL
  dominio/          Contratos dos lançamentos
  interface/        Acesso e sessão Streamlit
  migracoes/        Migrações Alembic v2
  servicos/         Importação, conciliação, auditoria, Excel e Assistente
  streamlit_app.py  Aplicação v2 para staging
contaview/          Aplicação Reflex anterior e lógica Python reaproveitada
web/                Aplicação Django anterior, preservada
tests/              Testes e arquivos de aceite fictícios ou anonimizados
scripts/            Utilitários de teste, migração e diagnóstico
faltando.md         Estado, evidências e próxima etapa
AGENTS.md           Instruções e restrições vigentes
```

## Ambiente local

Use Python e um ambiente virtual. Os comandos abaixo mostram o fluxo em PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure os segredos necessários por um canal seguro. Para executar a aplicação Streamlit contra o staging já provisionado, configure em `.streamlit/secrets.toml` as entradas abaixo com valores válidos; nunca inclua esse arquivo no Git:

```toml
APP_SENHA_HASH = "<hash Argon2id>"
CONTAVIEW_V2_STAGING_URL = "<URL restrita da aplicação no staging>"
CONTAVIEW_V2_STAGING_LEITURA_URL = "<URL exclusiva de leitura do Assistente>"
OPENAI_API_KEY = "<chave da OpenAI>"
```

O hash pode ser gerado interativamente por `.\.venv\Scripts\python.exe -m scripts.gerar_hash_senha_v2`. Não coloque senhas, hashes, URLs de conexão ou chaves no chat. Configure as credenciais equivalentes nos segredos privados do Streamlit para o ambiente de nuvem, sem reutilizar credenciais de produção em staging.

```powershell
.\.venv\Scripts\streamlit.exe run contaview_v2/streamlit_app.py
```

O código atual da tela aponta explicitamente para staging e não realiza migração automática. A falta da credencial de leitura impede a consulta do Assistente; não há fallback para a credencial de escrita.

## Testes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p '*v2*.py'
```

Os testes de integração PostgreSQL são ignorados nessa execução quando a URL de teste não está configurada. O utilitário `scripts/verificar_postgres_v2.py --somente-integracao` prepara um PostgreSQL local isolado; ele depende dos executáveis PostgreSQL em `temp/postgresql_v2_core/pgsql/bin`, que não são versionados e precisam ser instalados ou configurados no novo ambiente. Consulte o script e `faltando.md` antes de executá-lo. SQLite isolado não substitui esses testes.

O teste na nuvem usa o aplicativo privado de teste e apenas arquivos fictícios. A página v2 e a tela de acesso foram publicadas, mas o ciclo completo no navegador ainda precisa ser validado após a configuração dos segredos.

## Segurança e implantação

- Não criar projeto Supabase adicional nem gerar cobranças sem autorização.
- Não renomear, apagar ou alterar as tabelas antigas. Migrações v2 seguem PostgreSQL local e depois staging; a produção exige backup novo confirmado, testes isolados, verificação de RLS e implantação controlada.
- Não versionar `.env*` reais, `.streamlit/secrets.toml`, dumps, bancos locais, planilhas de clientes, diretórios temporários ou ambientes virtuais. `.env.example` contém somente exemplos.
- O dump e a cópia restaurada sem criptografia permanecem na máquina anterior. A confirmação da cópia criptografada e de seu SHA-256 continua pendente; preserve as cópias existentes até essa confirmação.
- O Assistente usa `gpt-6-luna` na implementação inicial. Antes de uso real, valide acesso ao modelo, condições do provedor e proteção dos dados.

## Continuidade

Leia `AGENTS.md` e o início de `faltando.md` antes de continuar. A próxima etapa é concluir a validação integrada do v2 na nuvem privada com dados fictícios; os testes feitos diretamente nos serviços não substituem a verificação da interface publicada.
