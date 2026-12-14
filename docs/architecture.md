# Arquitetura

## Visão geral e objetivo

O sistema automatiza a extração da árvore de cargos da Prefeitura do Rio (Portal SICI) e a atualização do Mapeamento de Funções Estratégicas (MFE), além de cruzamentos de lideranças (Líderes Cariocas e Liderança Feminina). É uma aplicação de desktop em Python, com interface gráfica (Tkinter), scraping via Selenium/Chrome e processamento de planilhas via pandas/openpyxl.

O ponto de entrada é `painel_principal.py`; o pacote pode ser distribuído como executável `--onedir` via PyInstaller.

O ponto de entrada alternativo `painel_http.py` mantém as rotinas offline e as perguntas de atualização/cruzamento, mas usa `fluxo_http.py` para coletar a administração direta com quatro trabalhadores HTTP. O fluxo entrega às rotinas existentes as cinco colunas do SICI e `data_extracao`, sem as colunas adicionais de competências/status do coletor HTTP. Coletas incompletas ou vazias não geram extração desse painel nem acionam MFE/lideranças. O painel exibe órgãos concluídos/total, rodada, tentativas, tempo e último órgão terminado ou atividade HTTP; atualiza a interface pela fila da thread de coleta. Os executáveis são empacotados separadamente e não devem compartilhar a pasta de saída durante testes.

Na atualização da MFE acionada pelo painel HTTP (extração e opção offline), `atualizador_MFE` recebe `classificacao_http=True` e usa `classificacao_http.py`. O módulo aplica as regras híbridas do projeto `machine-learning-MFE` na ordem primeiro escalão, termo técnico-operacional, base manual de órgão + área (rótulo único) e modelo SVM calibrado para pendências. Usa `modelo_areas.normalizar` com o mesmo comportamento do treinamento; o pipeline recebe o nome completo da área e calcula probabilidades, marcando revisão humana abaixo de 70% ou em caso de conflito manual. A saída preserva a coluna G e acrescenta uma aba `Auditoria Classificação HTTP` com origem, confiança e motivo da revisão. A classificação do painel Selenium e a chamada padrão do atualizador permanecem no modelo anterior.

**Alternativa experimental HTTP (separada do fluxo Selenium):** `scraper_sici_http.py` coleta órgãos em paralelo com `ThreadPoolExecutor`, por padrão com 4 trabalhadores (`--trabalhadores`; `1` para execução serial), limitado ao número de órgãos selecionados. Cada tarefa por órgão cria seu próprio `ColetorHTTP`, com sessão HTTP, cookies, estado WebForms e resultados independentes. Dentro dessa sessão, os postbacks de cada unidade são sequenciais: selecionam Informações Gerais, leem Competências e restauram Informações Gerais antes de avançar. Órgãos incompletos são tentados novamente em sessões novas, com o número configurado de trabalhadores reduzido pela metade até 1; `--pausa-recuperacao` controla a pausa (padrão: 5 segundos). Essa alternativa não representa paralelização do Selenium nos diagramas abaixo. A coleta aceita os escopos `direta`, `indireta` e `ambas`; na administração indireta parte da unidade Presidência como 1º escalão, e no escopo `ambas` o Excel final separa as abas `Direta` e `Indireta`. Evidência: `ColetorHTTP.competencias()`, `_coletar_orgao()`, `coletar()` e argumentos de execução em `main()`.

## Componentes e fronteiras

```mermaid
flowchart TB
    user[Usuário]:::external
    sici[Portal SICI]:::external
    subgraph app[Aplicação desktop]
        panel[[painel_principal.py]]:::code
        scraper[[scraper_sici_nome.py]]:::code
        mfe[[atualizador_MFE.py]]:::code
        ml[[area_negocio_ml.py]]:::code
        tercis[[calculadora_tercis.py]]:::code
        leaders[[match_lideres.py / gestores_equipes.py]]:::code
        config[[config_manager.py]]:::code
    end
    subgraph resources[Arquivos locais]
        cfg[/config.txt/]:::document
        base[(MFE_Base.xlsx)]:::data
        models[/model_fjg.pkl / vectorizer_fjg.pkl/]:::document
    end

    user --> panel
    panel --> scraper
    panel --> mfe
    panel --> leaders
    scraper --> sici
    scraper --> config --> cfg
    mfe --> ml --> models
    mfe --> tercis
    mfe --> base

    classDef data fill:#E3EDFF,stroke:#4A7BE8,color:#173467;
    classDef document fill:#EAE3FA,stroke:#8760C8,color:#30204E;
    classDef code fill:#F0EAFE,stroke:#7554B9,color:#30204E;
    classDef external fill:#FFF7D8,stroke:#C9AC2D,color:#4B3D0C,stroke-dasharray:5 3;
```

## Organização dos módulos

As implementações estão agora em `src/sici/`, agrupadas por responsabilidade. A migração altera imports e caminhos, não regras de negócio nem formatos de entrada/saída. Correspondência dos caminhos anteriores (na raiz) com os atuais:

| Caminhos anteriores | Diretório atual (mesmos basenames) |
|---|---|
| `painel_principal.py`, `painel_http.py`, `iniciar_sici_http.py` | `src/sici/interface/` |
| `scraper_sici_nome.py`, `scraper_sici_http.py`, `fluxo_http.py` | `src/sici/extracao/` |
| `atualizador_MFE.py`, `calculadora_tercis.py` | `src/sici/processamento/` |
| `area_negocio_ml.py`, `classificacao_http.py`, `modelo_areas.py` | `src/sici/classificacao/` |
| `match_lideres.py`, `gestores_equipes.py` | `src/sici/cruzamentos/` |
| `caminhos.py`, `config_manager.py` | `src/sici/configuracao/` |

Os arquivos raiz `painel_principal.py`, `painel_http.py`, `iniciar_sici_http.py` e `scraper_sici_http.py` permanecem como wrappers: adicionam `src` ao caminho de importação e preservam as entradas e os argumentos de execução anteriores. `src/modelo_areas.py` mantém o alias de compatibilidade para o modelo joblib e reexporta `normalizar`, sem mudança de comportamento. Os basenames usados nas tabelas e nos diagramas abaixo identificam as implementações nesses diretórios; referências com números de linha anteriores são históricas e não localizam linhas dos wrappers ou necessariamente das versões atuais.

| Módulo | Responsabilidade | Entrada | Saída |
|---|---|---|---|
| `painel_principal.py` | GUI e orquestração; inicia raspagem em thread e oferece rotinas offline | cliques do usuário | estado da interface |
| `scraper_sici_nome.py` | navega o Portal SICI, coleta a árvore e encadeia os próximos passos | Portal SICI | `sici_extracao_*.xlsx`, `sici_parcial.xlsx` |
| `atualizador_MFE.py` | aplica regras de classificação e regrava a aba editável do MFE | DataFrame/path SICI + config + bases opcionais | `MFE_Atualizada.xlsx` |
| `area_negocio_ml.py` | carrega modelos e prediz área de negócio | lista de áreas | lista de áreas de negócio |
| `calculadora_tercis.py` | calcula magnitude (tercis) a partir de empenhos | arquivo de empenhos | DataFrame agrupado |
| `match_lideres.py` | cruza lideranças (LC/PRLF) com o SICI | SICI + base de nomes | `planilha_cruzamento_PLC/PRLF.xlsx` |
| `gestores_equipes.py` | painel independente CGGI (gestores/ordenadores) | SICI + base CGGI | `resultado_cruzamento_{tarefa}.xlsx` |
| `config_manager.py` | cria e lê `config.txt` | `config.txt` | dicionários/listas |
| `caminhos.py` | centraliza a localização de recursos, configuração e saídas em Python e no executável | nome do recurso ou categoria de saída | caminho local |

### Relação entre scraping, regras, planilhas e executável

1. O **painel** (ou o executável) chama o **scraper**, que produz o DataFrame/planilha de extração.
2. O **atualizador MFE** consome essa extração, lê as **regras** de `config.txt`, usa o **ML** e os **tercis** e grava na **planilha** `MFE_Atualizada.xlsx`.
3. Os **cruzamentos** de lideranças são opcionais e reutilizam a mesma extração.

Não há banco de dados nem servidor: todo o estado transita por arquivos Excel/CSV locais.

## Fluxo de execução

```mermaid
sequenceDiagram
    participant U as Usuário
    participant P as Painel
    participant S as Scraper
    participant A as Atualizador MFE
    participant L as Match de Líderes

    U->>P: clica "Iniciar Raspagem Web"
    P->>S: iniciar_raspagem() em thread
    S->>S: navega no Portal SICI e coleta a árvore
    S->>S: salva sici_extracao_AAAAMMDD_HHMM.xlsx
    S->>U: pergunta: atualizar MFE?
    U-->>S: Sim ou Não
    S->>A: atualizar_planilha_mfe(df)
    A->>A: classifica e regrava a aba editável
    A-->>S: MFE_Atualizada.xlsx
    S->>U: pergunta: cruzar líderes?
    U-->>S: Sim ou Não
    S->>L: cruzar_planilhas(df)
    L-->>S: planilha_cruzamento_PLC ou PRLF.xlsx
```

A sequência acima mostra o caminho em que o usuário aceita as duas etapas opcionais; se responder "Não", a etapa correspondente é pulada. Os **acionamentos** são manuais; o processamento interno (navegação, classificação, escrita) é automático. Não há agendamento nem automação recorrente.

### A partir do `.exe` (ou de `python painel_principal.py`)

1. O módulo garante a existência de `config.txt` na raiz do projeto em Python ou ao lado do executável (`config_manager.CONFIG_FILE`).
2. A janela Tkinter é montada com 5 botões (`painel_principal.py:96-126`).
3. Cada botão dispara uma rotina:
   - **Raspagem web** → `executar_raspagem_completa()` inicia `iniciar_raspagem()` em uma thread (`painel_principal.py:14-26`).
   - **Somente Atualizar MFE** → seleciona um Excel SICI já extraído e chama `atualizar_planilha_mfe()` (`painel_principal.py:28-38`).
   - **Líderes Cariocas** → `cruzar_planilhas(arquivo, "PLC")` (`painel_principal.py:40-56`).
   - **Liderança Feminina** → `cruzar_planilhas(arquivo, "PRLF")` (`painel_principal.py:58-74`).
   - **Editar configurações** → abre `config.txt` no editor do sistema (`painel_principal.py:78-84`).

## Dependências externas

| Dependência | Uso | Observação |
|---|---|---|
| `selenium` + ChromeDriver | scraping do Portal SICI | requer Chrome instalado e driver compatível |
| `pandas`, `numpy` | manipulação e cruzamento de dados | |
| `openpyxl` | leitura/escrita preservando formatação | |
| `scikit-learn` (`joblib`) | carregamento e predição dos modelos `.pkl` | |
| `tkinter` | interface gráfica e diálogos | biblioteca padrão |
| `requests`, `beautifulsoup4` | coleta HTTP no painel alternativo | `scraper_sici_http.py`; não usados pela raspagem Selenium |

## Execução e configuração

- **Interpretado:** `python painel_principal.py`, pelo wrapper raiz; os módulos de implementação estão em `src/sici/`, conforme a tabela de correspondência.
- **Compilado:** executável gerado por PyInstaller (ver abaixo).
- **Painel HTTP:** `python painel_http.py` (ou executável independente gerado por `scripts/build-http.ps1`); reutiliza o mesmo atualizador e as rotinas de lideranças, sem importar Selenium.
- **Configuração:** `config.txt` é criado automaticamente com padrões se ausente e permanece editável na raiz do projeto em Python ou ao lado do executável. `config_manager.CONFIG_FILE` usa `caminhos.pasta_aplicacao()`; o painel abre esse caminho, independentemente do diretório corrente.

### Contrato de recursos e saídas locais

`caminhos.py` centraliza os caminhos sem alterar as regras de classificação ou os formatos das planilhas. A busca de recursos admite substituições na raiz da aplicação, o template em `resources/templates/` e os recursos dos modelos legado e HTTP (em `resources/models/legado/` e `resources/models/http/`), mantendo compatibilidade com a disposição antiga dos arquivos. `atualizador_MFE.py` resolve `MFE_Base.xlsx` por `recurso()`; `classificacao_http.py` também delega a localização a esse helper e mantém prioridade dos recursos externos editáveis sobre os embutidos. No modelo legado, `area_negocio_ml.obter_caminho()` usa `recurso(..., embutido_primeiro=True)`, preservando a preferência pelo recurso embutido no executável.

Os recursos foram movidos para esses diretórios: `MFE_Base.xlsx` para `resources/templates/`, conteúdo de `modelo_http/` para `resources/models/http/`, `model_fjg.pkl` e `vectorizer_fjg.pkl` para `resources/models/legado/`, e ícones para `resources/icons/`. Os arquivos históricos de resultados, extração e ZIP de entradas foram organizados em `data/resultados/`, `data/extracoes/` e `data/entradas/`. Na conferência informada desta etapa autorizada, os SHA-256 antes/depois dos 14 binários movidos são iguais; não houve alteração de conteúdo, schema, base, modelo ou regra.

| Categoria (`pasta_saida`) | Python, relativo à raiz do projeto | Executável, relativo à pasta do `.exe` |
|---|---|---|
| `extracoes` | `data/extracoes/` | própria pasta do `.exe` |
| `resultados` | `data/resultados/` | própria pasta do `.exe` |
| `logs` | `data/logs/` | própria pasta do `.exe` |
| `http` | `data/http/` | `resultados_http/` |

Extrações dos painéis (inclusive `sici_parcial.xlsx`) usam `extracoes`; MFE, cruzamentos e o relatório intermediário de tercis usam `resultados`; diagnósticos do painel HTTP usam `logs`. A CLI experimental `scraper_sici_http.py` usa `http` por padrão, mas `--saida-dir` continua permitindo escolher outro destino. A reorganização física dos recursos e arquivos históricos preserva esses destinos e a raiz do projeto usada pelo helper; os recursos continuam locais.

Evidências no diff revisado: chamadas a `pasta_saida()` em `scraper_sici_nome.py`, `fluxo_http.py`, `atualizador_MFE.py`, `match_lideres.py`, `gestores_equipes.py`, `calculadora_tercis.py` e `scraper_sici_http.main()`; delegação a `recurso()` em `area_negocio_ml.py` e `classificacao_http.py`. A disposição dos recursos de `caminhos.py` segue o contrato informado nesta reorganização; o novo arquivo não tem seu conteúdo incluído no contexto de diff disponibilizado.

## Construção e distribuição do executável

Os arquivos `gerar exe.txt` e `gerar exe http.txt` foram substituídos por `scripts/build-selenium.ps1` e `scripts/build-http.ps1`, que delegam o empacotamento comum a `scripts/build-app.ps1`. Acionamento manual em PowerShell:

```powershell
.\scripts\build-selenium.ps1
.\scripts\build-http.ps1
# Ambos aceitam caminhos alternativos:
.\scripts\build-http.ps1 -Python ".\.venv-http\Scripts\python.exe" -DistPath "dist/http" -WorkPath "build/http"
```

- **`--onedir`:** gera uma pasta com o `.exe` e as dependências; o `config.txt` fica editável fora do binário.
- **`--paths src`:** preservado nos builds Selenium e HTTP para localizar o pacote `sici` e o alias `src/modelo_areas.py`; as entradas continuam sendo os wrappers raiz.
- **Recursos embutidos (`--add-data`):** usam as origens em `resources/`, preservando os nomes internos de distribuição (`model_fjg.pkl`, `vectorizer_fjg.pkl`, `MFE_Base.xlsx` e, no HTTP, `modelo_http/`), além de `config.txt`. Os ícones vêm de `resources/icons/`.
- **Arquivos editáveis:** o script copia `config.txt` e `MFE_Base.xlsx` para o lado do `.exe`.
- **Seleção de Python e pastas:** ambos aceitam `-Python`, `-DistPath` e `-WorkPath`. O Selenium usa o Python padrão, salvo `-Python`, e gera `dist/selenium/Webscraper SICI/`. O HTTP usa `.venv-http` por padrão, saída `dist/http/Webscraper SICI HTTP/` e área de trabalho `build/http/`, preservando a pasta anterior `dist/http-hibrido/`.
- **Resolução de caminhos:** centralizada em `caminhos.py`, distinguindo execução interpretada e congelada e os recursos externos/embutidos; ver o contrato de recursos e saídas acima.

O build HTTP mantém as dependências de `requirements-http.txt` (incluindo scikit-learn 1.7.2), `--onedir --windowed --name "Webscraper SICI HTTP"` e inclui `modelo_http/` (modelo calibrado, metadados e base manual), o hidden import `modelo_areas`, base MFE, configuração e ícone, mas não coleta Selenium. O empacotamento HTTP preserva `--collect-all scipy` com `--collect-submodules scipy._external.array_api_compat.numpy` para disponibilizar os imports dinâmicos necessários ao carregamento do modelo MFE, incluindo `scipy._external.array_api_compat.numpy.fft` no PYZ, pois a primeira opção sozinha copia `fft.py`, mas não inclui esse módulo no PYZ. A nova pasta `dist/http/Webscraper SICI HTTP/` contém `.exe` e `_internal/`; a pasta anterior `dist/http-hibrido/` é preservada. Mantenha `config.txt` e `MFE_Base.xlsx` editáveis ao lado do `.exe`; `modelo_http/` externo, se existir, tem prioridade sobre a cópia embutida. O painel HTTP grava `sici_extracao_AAAAMMDD_HHMMSS_microssegundos.xlsx` somente após coleta completa, escrevendo antes em arquivo temporário. Não confundir com `iniciar_sici_http.py`, executável experimental de extração/comparação isolada, sem atualização do MFE.

### Diagnóstico de desempenho da coleta HTTP

`fluxo_http.py` grava `sici_http_diagnostico_AAAAMMDD_HHMMSS_microssegundos.jsonl` em `data/logs/` no Python ou ao lado do `.exe`, inclusive quando a coleta falha. Cada linha tem horário e tempo decorrido: início (modo `.exe`/Python, versão Python, SHA-256 da configuração e órgão opcional), descoberta, início/fim de cada rodada, duração e número de requisições de cada tentativa por órgão, atividade a cada 25 requisições ou quando uma demora pelo menos 10 segundos, coleta e gravação final. Respostas HTTP com status de erro produzem `resposta_http_erro`; quando falta a árvore `ContentPlaceHolder1_ua_treeview` ou o campo `__VIEWSTATE`, `resposta_inesperada` registra status, URL final, tipo/tamanho/hash do corpo, título, redirecionamentos, presença dos elementos e primeiros IDs, sem gravar HTML bruto. O log não inclui nomes de titulares nem conteúdos das competências; `segundos_http` é a soma das requisições do órgão e pode ser maior que o tempo decorrido em concorrência. A janela `--windowed` não exibe os `print` do coletor; por isso o painel recebe os eventos por callback e fila.

Para investigar diferença de tempo, compare esse diagnóstico com o JSON produzido por `python scraper_sici_http.py --administracao direta --trabalhadores 4` usando a mesma configuração, escopo e uma janela temporal próxima (a resposta do portal pode variar). Compare a duração da descoberta, os órgãos com mais `segundos_coleta`, tentativas/rodadas e o tempo de gravação; o tempo anterior à abertura do painel não é medido pelo diagnóstico. A conclusão da coleta não garante, por si só, que o portal retornou dados idênticos em momentos diferentes.

Para comparar o mesmo fluxo HTTP no interpretador e no executável sem clicar no painel, use `python painel_http.py --diagnostico-http --orgao GBP` e `& ".\dist\http\Webscraper SICI HTTP\Webscraper SICI HTTP.exe" --diagnostico-http --orgao GBP` no PowerShell (ajuste o caminho se usar `-DistPath`). Sem `--orgao`, a coleta abrange toda a administração direta. O argumento é apenas diagnóstico: a execução normal sem ele continua abrindo o painel. Confira se `config.txt` está ao lado do `.exe`, não somente em `_internal`; compare `config_sha256` dos dois logs. No Python, os diagnósticos ficam em `data/logs/` e as planilhas em `data/extracoes/`; no executável, ambos continuam ao lado do `.exe`.

> **Externo não verificado.** O repositório contém o comando de empacotamento, mas não um arquivo `.spec` versionado (`.spec` está no `.gitignore`). Não é possível confirmar que um executável distribuído corresponda exatamente a este código.

## Testes e automações disponíveis

- **Testes:** `tests/test_scraper_sici_http.py`, `tests/test_scraper_sici_http_paralelo.py` e `tests/test_fluxo_http.py` cobrem o coletor HTTP e a integração da extração com o formato de entrada do MFE; não substituem a validação do executável gerado em ambiente de distribuição.
- **Caminhos e layout:** `tests/test_caminhos.py` e `tests/test_integracao_layout.py` integram o inventário de testes da resolução de caminhos e da reorganização de módulos/recursos; não comprovam, sozinhos, uma coleta real ou a distribuição do executável.
- **Comando de descoberta:** `python -m unittest discover -s tests -t .` (não executado nesta revisão documental).
- **CI/CD:** `.github/workflows/verify.yml` está configurado para triagem e validação da documentação, não para testar o aplicativo, empacotar ou fazer deploy. A presença do workflow não comprova execução remota bem-sucedida. A revisão por IA é opcional, somente por disparo manual explícito e com modelo/credenciais configurados; veja [Manutenção](documentation-maintenance.md#disparo-manual-e-ci).
- **Agendamento:** não há cron/agendador; toda execução é iniciada manualmente.
- **Lint/tipagem:** nenhuma configuração identificada.

> A [Avaliação técnica](technical-review.md) registra a auditoria inicial; os testes listados acima foram adicionados posteriormente.
