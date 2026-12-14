"""Caminhos de recursos e saídas, independentes do diretório do terminal."""

from pathlib import Path
import sys


def pasta_projeto():
    return Path(__file__).resolve().parents[3]


def pasta_aplicacao():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return pasta_projeto()


def recurso(nome, embutido_primeiro=False):
    """Prioriza recursos editáveis externos; o modelo legado prioriza o embutido."""
    nome = Path(nome)
    externos = [pasta_aplicacao() / nome]
    internos = []
    if getattr(sys, "frozen", False):
        internos.append(Path(getattr(sys, "_MEIPASS", pasta_aplicacao() / "_internal")) / nome)
    else:
        if nome.parts[0] == "modelo_http":
            internos.append(pasta_projeto() / "resources/models/http" / Path(*nome.parts[1:]))
        elif nome.name in {"model_fjg.pkl", "vectorizer_fjg.pkl"}:
            internos.append(pasta_projeto() / "resources/models/legado" / nome)
        elif nome.name == "MFE_Base.xlsx":
            internos.append(pasta_projeto() / "resources/templates" / nome)
    candidatos = internos + externos if embutido_primeiro else externos + internos
    return next((p for p in candidatos if p.is_file()), candidatos[-1])


def pasta_saida(tipo):
    """Python usa data/<tipo>; a distribuição mantém saídas ao lado do .exe."""
    if getattr(sys, "frozen", False):
        pasta = pasta_aplicacao()
        if tipo == "http":
            pasta /= "resultados_http"
    else:
        pasta = pasta_projeto() / "data" / tipo
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta
