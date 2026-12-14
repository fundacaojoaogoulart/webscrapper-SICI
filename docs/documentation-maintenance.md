# Manutenção incremental da documentação

## Objetivo

O fluxo local segue: triagem Git determinística → contexto mínimo → revisão semântica somente quando necessária → validação. A triagem não usa IA e não prova, sozinha, a ausência de alteração semântica.

`technical-review.md` é a fotografia da auditoria inicial. Não é reescrito nas atualizações habituais.

## Ambiente

Execute os comandos na raiz do repositório. Use o Python da `.venv-docs` para instalar as dependências exclusivas da documentação:

```powershell
py -m venv .venv-docs
.\.venv-docs\Scripts\python.exe -m pip install -r requirements-docs.txt
```

Não é necessário ativar o ambiente nem ajustar o `PATH`. O site é local e privado, gerado em `.docs/mkdoc`. Para visualizar:

```powershell
.\.venv-docs\Scripts\python.exe -m mkdocs serve
# Alternativa PowerShell:
.\scripts\docs-serve.ps1
# Outra porta:
.\scripts\docs-serve.ps1 -Endereco 127.0.0.1:8001
```

Acesse `http://127.0.0.1:8000` (ou a porta escolhida), mantenha o terminal aberto e encerre com `Ctrl+C`. Alterações em `docs/` são recarregadas automaticamente. Para gerar somente o site estático:

```powershell
.\.venv-docs\Scripts\python.exe -m mkdocs build --strict
```

Chromium é necessário apenas para a validação visual automatizada, não para servir ou gerar o site:

```powershell
.\.venv-docs\Scripts\python.exe -m playwright install chromium
```

## Triagem

```powershell
.\.venv-docs\Scripts\python.exe scripts/docs-update.py prepare
```

O comando compara `HEAD` com a árvore de trabalho, incluindo não rastreados não ignorados. Para comparar revisões, use `--base origin/main --target HEAD`; o cálculo usa o merge-base.

Os resultados locais e ignorados são `.docs-update/result.json` e `.docs-update/review-context.json`. O segundo contém apenas diffs de arquivos permitidos, com limites de tamanho e exclusão de caminhos de credenciais conhecidos. As extensões permitidas incluem `.ps1` e `.toml`; arquivos de texto têm lista explícita (`config.txt`, `requirements.txt`, `requirements-http.txt`, `requirements-docs.txt`). Isso não dispensa a revisão de privacidade do contexto. O mapeamento versionado fica em `scripts/docs-dependencies.json`.

### Decisão

| Classificação | Ação |
|---|---|
| `skip` | Sem impacto conhecido; não atualizar nem reconstruir. |
| `regenerate` | Validar e reconstruir sem IA. |
| `review_ai` | O agente examina o contexto mínimo e propõe patch localizado ou nenhuma mudança. |
| `manual_review` | Exige confirmação humana antes de documentar comportamento. |

## Atualização com agente

```powershell
.\.venv-docs\Scripts\python.exe scripts/docs-update.py update
```

Esse comando **não chama LLM**. Ele prepara o contexto e valida quando a decisão é `regenerate`; nos casos `review_ai` e `manual_review`, informa que é necessária revisão localizada.

No OpenCode, selecione o agente `documentation-engineer`, use a skill `system-documentation` no modo `update` e solicite a revisão de `.docs-update/review-context.json`. O agente deve modificar apenas os documentos impactados e o mapa, quando necessário. Não são versionados modelo, conta, credenciais ou tokens.

### Disparo manual e CI

O workflow `.github/workflows/verify.yml` está configurado para triagem e validação da documentação em pull requests e pushes na `main`, publicando `.docs-update/` como artefato `documentation-triage`. Essa configuração não comprova execução remota bem-sucedida nem valida o aplicativo ou o executável.

A revisão por IA é opcional e fica disponível somente em `workflow_dispatch` com `run_ai=true`. Ela requer a variável `DOCS_AI_MODEL`, a credencial do provedor (`OPENAI_API_KEY` no template) e OpenCode no `PATH`. Não roda em PR não confiável, não faz commit automático e publica a proposta em `documentation-proposal.patch` como artefato.

## Validação

```powershell
.\.venv-docs\Scripts\python.exe scripts/docs-update.py validate
# Alternativa PowerShell:
.\scripts\docs-validate.ps1
```

Esse comando verifica as cinco páginas exigidas, links locais, cercas Markdown, estrutura Mermaid, mapa de dependências, executa o build estrito e renderiza os diagramas em Chromium com Playwright. A validação visual exige `playwright` e o navegador Chromium instalados. O validador verifica se o módulo `mkdocs` está disponível no interpretador corrente e chama `sys.executable -m mkdocs`, sem depender de um executável `mkdocs` no `PATH`. Os wrappers PowerShell usam o Python da `.venv-docs` da raiz, sem ativação do ambiente.

## Fontes externas

Git não observa mudanças diretas no Portal SICI nem nas bases externas de ordenadores, empenhos e lideranças. Registros individuais não exigem, por si, alteração da documentação técnica. Se o schema externo puder afetar o fluxo, revise somente metadados autorizados, como abas e cabeçalhos, sem importar dados pessoais.
