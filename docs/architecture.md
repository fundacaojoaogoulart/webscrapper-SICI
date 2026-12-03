# Arquitetura

## Visão geral e objetivo

O sistema automatiza a extração da árvore de cargos da Prefeitura do Rio (Portal SICI) e a atualização do Mapeamento de Funções Estratégicas (MFE), além de cruzamentos de lideranças (Líderes Cariocas e Liderança Feminina). É uma aplicação de desktop em Python, com interface gráfica (Tkinter), scraping via Selenium/Chrome e processamento de planilhas via pandas/openpyxl.

O ponto de entrada é `painel_principal.py`; o pacote pode ser distribuído como executável `--onedir` via PyInstaller.

O ponto de entrada alternativo `painel_http.py` mantém as rotinas offline e as perguntas de atualização/cruzamento, mas usa `fluxo_http.py` para coletar a administração direta com quatro trabalhadores HTTP. O fluxo entrega às rotinas existentes as cinco colunas do SICI e `data_extracao`, sem as colunas adicionais de competências/status do coletor HTTP. Coletas incompletas ou vazias não geram extração desse painel nem acionam MFE/lideranças. O painel exibe órgãos concluídos/total, rodada, tentativas, tempo e último órgão terminado ou atividade HTTP; atualiza a interface pela fila da thread de coleta. Os executáveis são empacotados separadamente e não devem compartilhar a pasta de saída durante testes.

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

1. O módulo garante a existência de `config.txt` ao lado do executável (`painel_principal.py:12`).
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

- **Interpretado:** `python painel_principal.py` (ou os módulos individuais, cada um com `if __name__ == "__main__"`).
- **Compilado:** executável gerado por PyInstaller (ver abaixo).
- **Painel HTTP:** `python painel_http.py` (ou executável independente gerado por `gerar exe http.txt`); reutiliza o mesmo atualizador e as rotinas de lideranças, sem importar Selenium.
- **Configuração:** `config.txt` é criado automaticamente com padrões se ausente (`config_manager.py:187-191`) e deve permanecer editável ao lado do executável.

## Construção e distribuição do executável

O comando de empacotamento está em `gerar exe.txt` (e reproduzido no README):

```powershell
pyinstaller --clean --onedir --windowed --noconfirm --collect-all selenium --collect-all sklearn --hidden-import joblib --add-data "model_fjg.pkl;." --add-data "vectorizer_fjg.pkl;." --add-data "MFE_Base.xlsx;." --add-data "config.txt;." --icon=icon.ico painel_principal.py
```

- **`--onedir`:** gera uma pasta com o `.exe` e as dependências; o `config.txt` fica editável fora do binário.
- **Recursos embutidos (`--add-data`):** `model_fjg.pkl`, `vectorizer_fjg.pkl`, `MFE_Base.xlsx`, `config.txt`.
- **Resolução de caminhos:** os módulos distinguem execução congelada (`sys.frozen`) e interpretada, buscando recursos em `sys._MEIPASS` (embutido) ou ao lado do executável (`sys.executable`) — ver `area_negocio_ml.py:22-51`, `atualizador_MFE.py:66-103`, `config_manager.py:6-11`.

O comando alternativo está em `gerar exe http.txt`: usa `--onedir --windowed --name "Webscraper SICI HTTP"` e inclui os mesmos modelos, base, configuração e ícone, mas não coleta Selenium. A pasta gerada é `dist/Webscraper SICI HTTP/`, com `.exe` e `_internal/`; mantenha `config.txt` e `MFE_Base.xlsx` editáveis ao lado do `.exe` na distribuição. O painel HTTP grava `sici_extracao_AAAAMMDD_HHMMSS_microssegundos.xlsx` somente após coleta completa, escrevendo antes em arquivo temporário. Não confundir com `iniciar_sici_http.py`, executável experimental de extração/comparação isolada, sem atualização do MFE.

### Diagnóstico de desempenho da coleta HTTP

`fluxo_http.py` grava `sici_http_diagnostico_AAAAMMDD_HHMMSS_microssegundos.jsonl` ao lado do programa, inclusive quando a coleta falha. Cada linha tem horário e tempo decorrido: início (modo `.exe`/Python, versão Python, SHA-256 da configuração), descoberta, início/fim de cada rodada, duração e número de requisições de cada tentativa por órgão, atividade a cada 25 requisições ou quando uma demora pelo menos 10 segundos, coleta e gravação final. O log não inclui nomes de titulares nem conteúdos das competências; `segundos_http` é a soma das requisições do órgão e pode ser maior que o tempo decorrido em concorrência. A janela `--windowed` não exibe os `print` do coletor; por isso o painel recebe os eventos por callback e fila.

Para investigar diferença de tempo, compare esse diagnóstico com o JSON produzido por `python scraper_sici_http.py --administracao direta --trabalhadores 4` usando a mesma configuração, escopo e uma janela temporal próxima (a resposta do portal pode variar). Compare a duração da descoberta, os órgãos com mais `segundos_coleta`, tentativas/rodadas e o tempo de gravação; o tempo anterior à abertura do painel não é medido pelo diagnóstico. A conclusão da coleta não garante, por si só, que o portal retornou dados idênticos em momentos diferentes.

> **Externo não verificado.** O repositório contém o comando de empacotamento, mas não um arquivo `.spec` versionado (`.spec` está no `.gitignore`). Não é possível confirmar que um executável distribuído corresponda exatamente a este código.

## Testes e automações disponíveis

- **Testes:** `tests/test_scraper_sici_http.py`, `tests/test_scraper_sici_http_paralelo.py` e `tests/test_fluxo_http.py` cobrem o coletor HTTP e a integração da extração com o formato de entrada do MFE; não substituem a validação do executável gerado em ambiente de distribuição.
- **CI/CD:** não há configuração de integração contínua (`.github/`, `.gitlab-ci.yml`, Jenkinsfile etc.).
- **Agendamento:** não há cron/agendador; toda execução é iniciada manualmente.
- **Lint/tipagem:** nenhuma configuração identificada.

> A [Avaliação técnica](technical-review.md) registra a auditoria inicial; os testes listados acima foram adicionados posteriormente.
