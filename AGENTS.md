# AGENTS.md — ContaView

## Direção vigente

O usuário confirmou em 01/12/2026 a arquitetura ContaView v2: aplicação web em Python e Streamlit, acesso privado pelo navegador, PostgreSQL no Supabase e dados de trabalho persistentes. O projeto não é um aplicativo desktop, API pública ou SaaS multi-tenant. O acesso de teste no Streamlit Community Cloud foi validado com a conta Google da contadora; o v2 completo ainda não foi publicado.

O código Django em `web/` e o Reflex em `contaview/` são implementações anteriores preservadas. Não apagá-los, migrar seus dados, alterar seu banco ou iniciar novas funcionalidades neles sem instrução explícita. `README.md` descreve o v2; orientações históricas em `etapas.md`, `docs/DESIGN_SYSTEM.md` e seções antigas de `faltando.md` sobre Django, Railway e Reflex não definem a direção atual. O documento de arquitetura v2 aprovado pelo usuário permanece referência para decisões de produto, sujeito às instruções posteriores do usuário.

## Retomada e continuidade

Leia este arquivo, `faltando.md`, `README.md`, `etapas.md` e `docs/DESIGN_SYSTEM.md` no início da sessão, distinguindo registros históricos das decisões vigentes. Consulte as skills pertinentes às tecnologias efetivamente usadas. Antes de alterar código, confira a próxima etapa vigente no início de `faltando.md`.

O usuário autorizou em 03/12/2026 a execução contínua das etapas do projeto. Ao concluir cada etapa, execute os testes pertinentes e registre em `faltando.md` o que foi feito, evidências, limitações e próxima etapa; depois inicie a próxima etapa sem solicitar nova autorização entre etapas. A continuidade não elimina restrições explícitas de segurança, produção, dados reais, despesas ou outras decisões reservadas ao usuário. Se uma ação depender de informação ou acesso indisponível, avance no que for independente e explique objetivamente o bloqueio.

## Segurança e ambientes

- Não renomear, apagar ou alterar o esquema antigo nem copiar dados reais para staging.
- O banco existente deve ser preservado. O desenvolvimento usa PostgreSQL local; staging usa somente dados fictícios em `contaview_v2_staging` e papel restrito sem acesso ao esquema antigo. Não criar projeto Supabase adicional nem incorrer em cobranças sem autorização.
- Migrações Alembic v2 devem ser testadas primeiro no PostgreSQL local e depois no staging, registrando evidências. Mudanças em produção dependem de backup novo confirmado, testes isolados, implantação controlada e verificação de RLS e permissões. Não presumir autorização para criar ou migrar o esquema de produção.
- Não apagar o dump nem a cópia restaurada sem criptografia antes da confirmação da cópia criptografada e do SHA-256. Após a confirmação, orientar a remoção segura das cópias e artefatos não criptografados.
- Credenciais, URLs e chaves ficam no ambiente local ou nos segredos do Streamlit, nunca no código, no navegador, nos logs ou no repositório. Verifique `.gitignore` ao introduzir novos arquivos sensíveis.
- O acesso em nuvem deve permanecer privado, com conta Google autorizada; o login adicional por hash pertence ao servidor. Staging e produção devem usar credenciais separadas e restritas. A aplicação v2 não está liberada para dados reais antes da validação e implantação controladas.
- Consultas e alterações contábeis devem validar a empresa, a competência e o lote no servidor. Operações de gravação devem ser transacionais e evitar misturar empresas ou competências.

## Regras do produto

- A importação recebe XLSX, XLS e CSV, oferece quatro métodos de sugestão em cascata, trata datas ambíguas e exige confirmação do mapeamento. Mapeamentos confirmados são isolados por empresa, origem e estrutura. Preservar dados e posições originais para rastreabilidade; erros devem ser apresentados sem descarte silencioso.
- Validar a empresa e a competência antes de salvar; não mesclar ou substituir automaticamente períodos existentes. Os valores monetários v2 são armazenados em centavos inteiros e exibidos em reais; datas são exibidas em `DD/MM/AAAA` e competências em `MM/AAAA`.
- Distinguir decisões automáticas, sugestões e decisões humanas. Nunca confirmar conciliação ambígua, aprovar lote ou gravar lançamento por decisão autônoma da IA. Revisar ocorrência de auditoria não equivale a confirmar conciliação.
- As regras contábeis e de leitura ficam em serviços Python; a interface Streamlit orquestra o fluxo, não substitui validações do servidor. Não usar estado global compartilhado entre usuários.
- O Assistente é somente leitura, recebe apenas dados filtrados e necessários, e não envia CPF, CNPJ individual ou dados nominais de terceiros ao modelo. Consultas devem respeitar o contexto validado. Não divulgar chaves ao cliente.
- A interface e as mensagens usam português brasileiro, sem emojis. Relatórios para usuárias não expõem colunas técnicas desnecessárias. O design system é referência visual, sem obrigar a reproduzir a arquitetura das aplicações antigas.
- Novas dependências devem ser justificadas e registradas junto da alteração; não adicionar cliente de LLM ou biblioteca de autenticação externa sem autorização.

## Organização e verificações

- `contaview_v2/servicos/`: leitura, mapeamento e regras de conferência e auditoria.
- `contaview_v2/adaptadores/`: acesso transacional ao PostgreSQL e definição das tabelas v2.
- `contaview_v2/migracoes/`: migrações Alembic dos esquemas v2 autorizados.
- `contaview_v2/streamlit_app.py` e `contaview_v2/interface/`: interface e acesso.
- `tests/` e `scripts/`: testes e verificações; testes de integração PostgreSQL local são necessários para regras de persistência, permissões e concorrência.

Ao trabalhar em Supabase, PostgreSQL ou migrações, consulte as skills correspondentes antes de modificar banco ou SQL. A documentação histórica das aplicações Django e Reflex pode ser consultada para manutenção especificamente autorizada, mas não altera estas regras do v2.
