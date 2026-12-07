"""Funções usadas pelo modelo calibrado do projeto machine-learning-MFE.

O artefato joblib referencia `modelo_areas.normalizar` ao ser desserializado.
Manter esta função idêntica à versão usada no treinamento.
"""

import re
import unicodedata

import pandas as pd


COLUNAS = ["orgao", "escalao", "area", "cargo", "area_negocio"]


def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor).strip().lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def carregar_planilha(caminho):
    """Lê as abas classificadas da base manual, com o cabeçalho original."""
    partes = []
    abas = []
    with pd.ExcelFile(caminho, engine="openpyxl") as arquivo:
        for aba in arquivo.sheet_names:
            bruto = pd.read_excel(arquivo, sheet_name=aba, header=None, dtype=str).fillna("")
            for i in range(min(10, len(bruto))):
                nomes = [normalizar(v) for v in bruto.iloc[i]]
                if not {"area", "area de negocio", "escalao"}.issubset(nomes):
                    continue
                dados = bruto.iloc[i + 1:].copy()
                df = pd.DataFrame(index=dados.index)
                for destino, origem in zip(
                    COLUNAS, ["orgao", "escalao", "area", "nome do cargo", "area de negocio"]
                ):
                    df[destino] = dados.iloc[:, nomes.index(origem)] if origem in nomes else ""
                df["aba"] = aba
                df["linha_excel"] = dados.index + 1
                df = df.loc[df[COLUNAS].apply(lambda s: s.str.strip()).ne("").any(axis=1)]
                partes.append(df)
                abas.append({"aba": aba, "linhas": len(df)})
                break
    if not partes:
        raise ValueError("Não foram encontradas abas com Área, Escalão e Área de Negócio.")
    return pd.concat(partes, ignore_index=True), abas
