"""Compatibilidade com o caminho gravado nos modelos joblib existentes."""

from sici.classificacao.modelo_areas import COLUNAS, carregar_planilha, normalizar

__all__ = ["COLUNAS", "carregar_planilha", "normalizar"]
