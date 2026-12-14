# 🤖 Automação SICI - Prefeitura do Rio

📐 **Documentação para desenvolvedores:** [arquitetura, fluxo de dados e sequência](docs/index.md).

## Documentação técnica local

Execute os comandos na raiz do repositório. O MkDocs usa um ambiente separado do aplicativo.

### Preparar uma vez

```powershell
py -m venv .venv-docs
.\.venv-docs\Scripts\python.exe -m pip install -r requirements-docs.txt
```

### Abrir no navegador

```powershell
.\.venv-docs\Scripts\python.exe -m mkdocs serve
```

Acesse **http://127.0.0.1:8000**. Mantenha o terminal aberto; as alterações em `docs/` são recarregadas automaticamente. Encerre com `Ctrl+C`.

Também é possível usar `.\scripts\docs-serve.ps1`. Para outra porta: `.\scripts\docs-serve.ps1 -Endereco 127.0.0.1:8001`.

### Gerar e validar

```powershell
# Site estático em .docs/mkdoc/
.\.venv-docs\Scripts\python.exe -m mkdocs build --strict

# Chromium é necessário apenas para a validação visual automatizada
.\.venv-docs\Scripts\python.exe -m playwright install chromium
.\.venv-docs\Scripts\python.exe scripts/docs-update.py validate
```

O último comando valida páginas, links, build e diagramas. Também está disponível `.\scripts\docs-validate.ps1`. Não é necessário ativar o ambiente nem ajustar o `PATH`.

Após modificar código, execute `.\.venv-docs\Scripts\python.exe scripts/docs-update.py prepare` e revise o contexto em `.docs-update/`. O comando `update` **não chama IA automaticamente**; `review_ai` requer revisão localizada e `manual_review` requer confirmação humana.

Veja o procedimento em [Manutenção incremental da documentação](docs/documentation-maintenance.md). O GitHub Actions valida a documentação em pull requests e pushes na `main`; a revisão por IA é opcional e manual.

Este projeto é um conjunto de ferramentas de Web Scraping e Processamento de Dados desenvolvido para automatizar a extração de dados do SICI, atualizar a planilha do MFE (Mapeamento de Funções Estratégicas) com os dados extraídos e validar a prevalencia de lideranças (Líderes Cariocas e Lideranças Femininas) em cargos, além de fornecer planilhas de auditoria sobre os dados adicionados e excuiídos da planilha do MFE.



---

## 🏗️ Visão Geral e Orquestração

Há dois painéis Tkinter: **`painel_http.py`** coleta por HTTP e **`painel_principal.py`** mantém a coleta Selenium/Chrome. Os arquivos na raiz são entradas de execução; as implementações ficam em `src/sici/`.

### Início rápido — HTTP

```powershell
py -m venv .venv-http
.\.venv-http\Scripts\python.exe -m pip install -r requirements-http.txt
.\.venv-http\Scripts\python.exe painel_http.py
```

O painel HTTP coleta a administração direta com quatro trabalhadores e mantém as rotinas offline de atualização MFE e cruzamento de lideranças. A atualização MFE desse painel usa classificação híbrida, com regras, base manual e modelo calibrado; confiança abaixo de 70% ou conflito manual exige revisão. A saída inclui a aba `Auditoria Classificação HTTP`.

O coletor independente também aceita `direta`, `indireta` e `ambas`: consulte `.\.venv-http\Scripts\python.exe scraper_sici_http.py --help`. Ele não executa a atualização MFE automaticamente.

Para o painel Selenium, prepare um ambiente com `requirements.txt`, mantenha Chrome instalado e execute `python painel_principal.py`. Esse fluxo usa o classificador legado e revisão abaixo de 75%.

### Organização dos arquivos

```text
src/sici/
  interface/       # Painéis e entrada interativa
  extracao/        # Coletores HTTP, Selenium e fluxo HTTP
  processamento/  # Atualizador MFE e tercis
  classificacao/  # Classificação híbrida e legada
  cruzamentos/    # Lideranças e gestores
  configuracao/   # config_manager e caminhos centralizados
src/modelo_areas.py # Compatibilidade com os modelos joblib existentes
resources/
  icons/
  templates/      # MFE_Base.xlsx
  models/http/
  models/legado/
data/
  entradas/       # Bases operacionais locais
  extracoes/      # Extrações dos painéis em Python
  resultados/     # MFE, tercis e cruzamentos em Python
  logs/           # Diagnósticos HTTP em Python
  http/           # Coletor HTTP independente em Python
scripts/          # Build de executáveis e manutenção da documentação
docs/             # Fontes do MkDocs; rascunhos preservados em notas/
tests/            # Testes com portal simulado e integração offline
build/            # Temporários do PyInstaller (ignorado)
dist/             # Pacotes distribuíveis (ignorado)
.docs/mkdoc/      # Site gerado (ignorado)
.docs-update/     # Contexto local de revisão (ignorado)
```

O `config.txt` continua editável na raiz. Recursos e saídas são resolvidos sem depender da pasta em que o terminal foi aberto. Dados históricos já versionados foram preservados; novos arquivos operacionais em `data/` são ignorados pelo Git.

Os lançadores da raiz funcionam sem instalar o pacote. Para desenvolvimento com imports `sici.*` e execução dos módulos por `python -m`, instale opcionalmente em modo editável no ambiente do aplicativo:

```powershell
.\.venv-http\Scripts\python.exe -m pip install --no-deps -e .
# Exemplo de módulo independente, após a instalação editável:
.\.venv-http\Scripts\python.exe -m sici.extracao.scraper_sici_http --help
```

As dependências continuam nos arquivos `requirements*.txt`. A distribuição para usuários é feita pelos scripts PyInstaller; a instalação editável usa os recursos deste clone.

Para executar os testes sem acessar o portal:

```powershell
.\.venv-http\Scripts\python.exe -m unittest discover -s tests -t .
```

O painel centraliza o acesso a rotinas principais e orquestra scripts secundários:
1. **Raspagem Web (`scraper_sici_nome.py`):** Navegação automatizada no site do SICI para extrair a árvore de cargos atualizada.
2. **Atualização do MFE (`atualizador_MFE.py`):** Injeção estrutural de adições, exclusões e regras de negócio na planilha do Mapeamento de Funções Estratégicas.
3. **Validação de Líderes e Liderança Feminina (`match_lideres.py`):** Cruzamento de bases para identificar quais integrantes da Rede de Líderes Cariocas ou Liderança Feminina estão ocupando cargos estratégicos comissionados, segundo critérios do MFE.

Além dos módulos principais, o sistema orquestra nativamente os seguintes scripts e dependências internas:
- **`calculadora_tercis.py`**: Auxilia a atualização do MFE, processando planilhas financeiras (empenhos) para calcular o poder de decisão sobre orçamento.
- **`area_negocio_ml.py`**: Módulo de Machine Learning que consome os modelos treinados **`model_fjg.pkl`** e **`vectorizer_fjg.pkl`** para classificar e prever automaticamente a área de negócio dos cargos da prefeitura.
- **`config_manager.py`**: Script centralizado para ler, criar e gerenciar o arquivo `config.txt`.

---

## Como gerar um novo executável

### HTTP

Depois de preparar `.venv-http`:

```powershell
.\scripts\build-http.ps1
```

O pacote será criado em `dist/http/Webscraper SICI HTTP/`. O script inclui o SciPy e os imports dinâmicos necessários ao modelo e copia `config.txt` e `MFE_Base.xlsx` para junto do executável. As pastas anteriores `dist/http-hibrido/` e `dist/Webscraper SICI HTTP/` são preservadas.

### Selenium

Use o Python do ambiente em que instalou `requirements.txt`:

```powershell
.\scripts\build-selenium.ps1 -Python .\.venv\Scripts\python.exe
```

O pacote será criado em `dist/selenium/Webscraper SICI/`. Ambos os scripts aceitam `-Python`, `-DistPath` e `-WorkPath`. Substituem os antigos arquivos `gerar exe*.txt`.

### Distribuição

Copie a **pasta inteira**, contendo o `.exe`, `_internal/`, `config.txt` e `MFE_Base.xlsx`. Na execução distribuída, as saídas dos painéis continuam ao lado do `.exe`; o coletor independente usa `resultados_http/`.

Para alterar apenas regras do `config.txt` externo, salve o arquivo ao lado do executável e reinicie o programa. Não é necessário recompilar. Uma pasta `modelo_http/` ao lado do executável HTTP tem prioridade sobre os modelos embutidos.

## 🔄 Fluxo de Trabalho (Workflow)

O fluxo abaixo descreve o painel Selenium. No painel HTTP a coleta usa requisições, sem abrir Chrome, e só prossegue quando todos os órgãos concluem; falhas e coletas vazias interrompem o fluxo.

1. O usuário abre o Painel Principal e clica em **Iniciar Raspagem Web**.
2. O robô (Selenium) abre o navegador, entra no SICI e começa a varrer todos os órgãos, ignorando os locais definidos no arquivo de filtro (`config.txt`), e salva uma planilha bruta extraída.
3. Ao término da raspagem, o sistema identifica que novos dados foram gerados e **pergunta proativamente** ao usuário se ele deseja seguir para as próximas etapas (MFE e/ou Líderes).
4. Se o usuário aceitar, os scripts de cruzamento são acionados em sequência, alimentando-se automaticamente da planilha recém-gerada, aplicando regras de negócio complexas, atualizando as planilhas finais e gerando relatórios de auditoria.

---

## 🎛️ Funcionalidades do Painel (Botões)

- **1. Iniciar Raspagem Web (SICI):** Executa o fluxo completo. Abre o navegador, realiza o web scraping no SICI, gera o arquivo Excel bruto com nomes dos titulares e encadeia (via pop-ups) as atualizações subsequentes.
- **2. Somente Atualizar MFE:** Rotina offline. Permite ao usuário pular a etapa do navegador e usar uma planilha do SICI já extraída anteriormente no seu computador para atualizar a planilha do MFE.
- **3. Somente Contabilizar Líderes Cariocas (Minibios):** Rotina offline. Cruza uma base do SICI já existente com uma planilha com nomes (exemplo: Minibios) para checar o *status* de comissionamento das lideranças (Líderes Cariocas).
- **4. Somente Contabilizar Liderança Feminina:** Rotina offline. Semelhante à validação de Líderes Cariocas, mas cruza a base com a planilha com a listagem de integrantes do Programa de Liderança Feminina.
- **5. Editar Configurações Gerais (config.txt):** Abre o bloco de notas de configuração (`config.txt`) permitindo adicionar ou remover siglas/palavras que o robô deve ignorar na hora de varrer o SICI e outras configurações de preenchimento do atualizador do MFE.

---

## ⚠️ Requisitos e Padrões de Planilhas

Para que o cruzamento de dados via *Pandas* e a injeção via *Openpyxl* funcionem perfeitamente, as planilhas de entrada e saída possuem restrições rígidas.

### 1. Planilha MFE (Mapeamento de Funções Estratégicas)
A planilha MFE é o documento mais sensível do processo. O script edita diretamente a aba **"Todas as Funções (Editável)"**.
- **PROIBIDO ALTERAR A ORDEM DAS COLUNAS:** O script realiza injeções via mapeamento físico por índices. A estrutura *deve* respeitar a seguinte ordem para os cálculos automatizados:
  - **Coluna B (2):** Órgão
  - **Coluna C (3):** Escalão
  - **Coluna D (4):** Área
  - **Coluna E (5):** Nome do Cargo
  - **Coluna F (6):** Tipo de Cargo *(Alimentada via dicionário interno)*
  - **Coluna H (8):** Macro Área *(Alimentada via dicionário interno)*
  - **Coluna J (10):** Autonomia para ordenar despesa
  - **Coluna L (12):** Poder de Decisão sobre o Orçamento
  - **Coluna M (13):** Titular*

### 2. Planilha de Ordenadores de Despesa (CSV ou Excel)
Quando requisitada, esta planilha é usada para verificar o poder orçamentário.
- Deve possuir uma coluna chamada **"Usuário"**. Se não existir, o script tentará usar a terceira coluna (Índice C) ou a primeira coluna (Índice A) como plano de contingência.

### 3. Planilha de Empenhos (CSV ou Excel)
Para a verificação da magnitude de orçamento ordenado, o script espera uma planilha com as seguintes 4 colunas: "Unidade Gestora / Assinatura Empenho", "Valor Empenhado", "Valor Cancelado" e "Valor Líquido".

### 4. Planilha com nomes para cruzamento SICI x LC ou PRLF
- Deve, obrigatoriamente, possuir uma coluna com o cabeçalho exato **`NOME`** na primeira aba. A falta dessa coluna aborta a operação.

---

## ⚙️ Arquivos de Configuração (.txt)

O sistema possui inteligência externa gerida por arquivos de texto, permitindo configurações sem necessidade de alterar o código-fonte (Python). **Se os arquivos não existirem na pasta, o script os cria automaticamente com os padrões de fábrica na primeira execução.**

- **`config.txt`:** Lista de palavras e siglas genéricas (ex: *escola, hospital, vila olímpica*). Qualquer ramo no SICI que contenha uma dessas palavras será ignorado pela raspagem para otimizar o tempo e focar nos cargos administrativos/liderança.
- O arquivo também define regras rígidas para a Coluna L do MFE. Possui a tag `[CARGO_EXATO]` (onde o nome do cargo deve bater perfeitamente, ex: *Subsecretário*) e a tag `[AREA_CONTEM]` (onde basta que o termo esteja dentro do nome da área, ex: *Coordenadoria Regional de Educação*). Cargos enquadrados nestas regras recebem nota máxima em Poder de Decisão, independente de serem ordenadores ou não.
- Nesse arquivo também há os dicionários `[TIPOS_CARGO]` que mapeia os valores a serem preenchidos na coluna F e o dicionário `[MACRO_AREAS]` que mapeia of valores a serem preenchidos na coluna H com base no órgão.

---

## 📤 Saídas e Resultados Gerados

A automação não sobrescreve os dados de maneira opaca. Toda execução gera rastreabilidade:

1. **Extração SICI:** `sici_extracao_AAAAMMDD_HHMM.xlsx` no Selenium; `sici_extracao_AAAAMMDD_HHMMSS_microssegundos.xlsx` no painel HTTP. Em Python ficam em `data/extracoes/`.
2. **`MFE_Atualizada`:** É gerada uma planilha MFE Atualizada com os dados extraídos do SICI, usando uma planilha MFE_Base como referência de cabeçalhos.
3. **`planilha_cruzamento_PLC/PRLF.xlsx`:** Arquivo final resultante do script de líderes cariocas/liderança feminina, adicionando as colunas `status`, `área` e `cargo` aos dados originais do Minibios.

MFE e cruzamentos em Python ficam em `data/resultados/`. O painel HTTP também produz `sici_http_diagnostico_*.jsonl` em `data/logs/`. O coletor independente grava em `data/http/`, ou na pasta indicada por `--saida-dir`.

---

## 📦 Bibliotecas e Dependências Externas (Python)

O projeto requer diversas bibliotecas Python, que estão detalhadas no arquivo `requirements.txt`. Dentre as principais:
- **`pandas`** e **`numpy`**: Usadas de forma pesada em todos os scripts para cruzamento de dados e cálculos vetorizados.
- **`selenium`**: Motor do web scraping que automatiza o navegador no script `scraper_sici_nome.py`.
- **`openpyxl`**: Utilizada no `atualizador_MFE.py` para injeção de dados formatados sem quebrar a estrutura (cores e layouts) da planilha original do Excel.
- **`scikit-learn` (`sklearn`)**: Motor de predição utilizado no `area_negocio_ml.py` em conjunto com os arquivos pickle (`.pkl`).
