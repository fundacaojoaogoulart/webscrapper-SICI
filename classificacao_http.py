"""Classificação híbrida da MFE HTTP, adaptada de machine-learning-MFE.

Prioridade: primeiro escalão, termos técnico-operacionais, base manual por
órgão + área (sem conflito), e por fim SVM calibrado para os casos restantes.
"""

from functools import lru_cache
from pathlib import Path
import re
import sys

import joblib
import numpy as np
import pandas as pd

from modelo_areas import carregar_planilha, normalizar


LIMIAR_REVISAO = 0.70
MODELO = "modelo_http/modelo_svm_nome_completo.pkl"
BASE_MANUAL = "modelo_http/base_manual_areas.xlsx"
TERMOS_TECNICO_OPERACIONAIS = (
    "escola", "ciep", "creche", "centro de educação de jovens e adultos",
    "edi", "c.m.", "e.m.", "espaço de desenvolvimento infantil",
    "biblioteca escolar", "centro de desenvolvimento de educação integrada",
    "hospital", "gerência do parque",
    "centro de referência de assistência social",
    "centro de referência da assistência social",
    "centro de referência especializado de assistência social",
    "centro de referência especializado da assistência social",
    "centro municipal de referência", "fundo municipal",
    "unidade municipal de reinserção", "central de recepção",
    "centro de cidadania", "vila olímpica", "casa viva", "centro esportivo",
    "junta especial", "juntas", "museu histórico",
)
PADRAO_TECNICO_OPERACIONAL = re.compile(
    r"\b(?:" + "|".join(re.escape(normalizar(termo)) for termo in TERMOS_TECNICO_OPERACIONAIS) + r")\b"
)


def recurso(nome):
    """Recursos editáveis externos têm prioridade sobre os embutidos no .exe."""
    pasta = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    candidatos = [pasta / nome]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidatos.append(Path(sys._MEIPASS) / nome)
    for candidato in candidatos:
        if candidato.is_file():
            return candidato
    raise FileNotFoundError(f"Recurso da classificação HTTP não encontrado: {nome}")


def texto_exato(valor):
    return "" if pd.isna(valor) else str(valor).strip()


def escalao_chave(valor):
    texto = texto_exato(valor)
    if normalizar(texto) in {"primeiro", "primeiro escalao"}:
        return "1"
    match = re.fullmatch(r"(\d+)(?:\.0+|[º°ªo])?(?:\s+escal[aã]o)?", texto, re.IGNORECASE)
    return str(int(match[1])) if match else ""


def setor_tecnico_operacional(valor):
    return bool(PADRAO_TECNICO_OPERACIONAL.search(normalizar(texto_exato(valor))))


@lru_cache(maxsize=1)
def carregar_recursos():
    modelo = joblib.load(recurso(MODELO))
    if not hasattr(modelo, "predict_proba"):
        raise ValueError("O modelo HTTP não oferece probabilidades calibradas.")
    dados, _ = carregar_planilha(recurso(BASE_MANUAL))
    candidatos = {}
    for r in dados.itertuples(index=False):
        chave = (texto_exato(r.orgao), texto_exato(r.area))
        rotulo = texto_exato(r.area_negocio)
        if all(chave) and rotulo:
            candidatos.setdefault(chave, set()).add(rotulo)
    regras = {k: next(iter(v)) for k, v in candidatos.items() if len(v) == 1}
    conflitos = {k for k, v in candidatos.items() if len(v) > 1}
    return modelo, regras, conflitos


def classificar(dados):
    """Retorna uma classificação por linha, sem reduzir áreas de órgãos distintos."""
    modelo, regras, conflitos = carregar_recursos()
    resultados = []
    pendentes = []
    for i, r in enumerate(dados.itertuples(index=False)):
        orgao = texto_exato(r[0])
        escalao = escalao_chave(r[1])
        area = texto_exato(r[2])
        chave = (orgao, area)
        resultado = {
            "classe": "", "origem": "", "confianca": None,
            "revisao": "Não", "motivo": "",
        }
        if escalao == "1":
            resultado.update(classe="Administrativo", origem="Regra: primeiro escalão")
        elif setor_tecnico_operacional(area):
            resultado.update(classe="Técnico-Operacional", origem="Regra: termo técnico-operacional no setor")
        elif all(chave) and chave in regras:
            resultado.update(classe=regras[chave], origem="Regra: órgão + área manual exata")
        else:
            resultado["origem"] = "ML"
            resultado["motivo"] = (
                "Órgão ou setor/área ausente" if not all(chave) else
                "Classificações manuais conflitantes" if chave in conflitos else
                "Órgão + área sem correspondência exata"
            )
            pendentes.append((i, area, chave in conflitos))
        resultados.append(resultado)

    validos = [(i, area, conflito) for i, area, conflito in pendentes if normalizar(area)]
    for i, area, _ in pendentes:
        if not normalizar(area):
            resultados[i].update(revisao="Sim", motivo="Setor/área vazio ou inválido")
    if validos:
        probabilidades = modelo.predict_proba(pd.DataFrame({"area": [area for _, area, _ in validos]}))
        for (i, _, conflito), probs in zip(validos, probabilidades):
            confianca = float(np.max(probs))
            classe = str(modelo.classes_[np.argmax(probs)])
            revisao = conflito or confianca < LIMIAR_REVISAO
            resultados[i].update(
                classe=classe, confianca=confianca, revisao="Sim" if revisao else "Não",
                motivo=("Classificações manuais conflitantes; sugestão ML para revisão" if conflito
                        else "Confiança abaixo do limiar" if revisao else ""),
            )
    return pd.DataFrame(resultados, columns=["classe", "origem", "confianca", "revisao", "motivo"])


def texto_mfe(resultado):
    """Mantém a indicação de revisão visível na coluna G da MFE."""
    classe = resultado["classe"]
    if resultado["revisao"] != "Sim":
        return classe
    confianca = resultado["confianca"]
    if confianca is None or pd.isna(confianca):
        return "⚠️ REVISÃO MANUAL: Área vazia ou inválida"
    motivo = "conflito manual; " if "conflitantes" in resultado["motivo"] else ""
    return f"⚠️ REVISÃO MANUAL ({motivo}{confianca * 100:.2f}% de Confiança): {classe}"
