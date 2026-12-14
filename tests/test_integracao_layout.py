"""Valida a atualização offline com recursos reais e arquivos sintéticos."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import openpyxl
import pandas as pd

from sici.classificacao import classificacao_http
from sici.configuracao import caminhos, config_manager
from sici.processamento import atualizador_MFE


class IntegracaoLayoutTest(unittest.TestCase):
    def test_mfe_http_carrega_modelo_serializado_e_grava_resultado_fora_do_codigo(self):
        dados = pd.DataFrame([
            ["GBP", "1º", "Gabinete", "Chefe de Gabinete", "Pessoa Sintética A"],
            ["GBP", "2º", "Coordenadoria de planejamento", "Coordenador I", "Pessoa Sintética B"],
        ], columns=["órgão", "escalão", "área", "cargo", "titular"])
        with tempfile.TemporaryDirectory() as temporario:
            pasta = Path(temporario)
            base = pasta / "base.xlsx"
            wb = openpyxl.Workbook()
            wb.active.title = atualizador_MFE.NOME_ABA
            wb.active.append([f"Coluna {i}" for i in range(1, 14)])
            wb.save(base)
            hash_config = Path(config_manager.CONFIG_FILE).read_bytes()
            with patch.object(atualizador_MFE, "inicializar_tkinter"), \
                 patch.object(atualizador_MFE, "recurso", return_value=base), \
                 patch.object(atualizador_MFE, "pasta_saida", return_value=pasta), \
                 patch.object(atualizador_MFE.messagebox, "askyesno", return_value=False), \
                 patch.object(atualizador_MFE.messagebox, "showinfo"), \
                 patch.object(atualizador_MFE.messagebox, "showerror") as erro:
                atualizador_MFE.atualizar_planilha_mfe(dados, classificacao_http=True)
            erro.assert_not_called()
            resultado = openpyxl.load_workbook(pasta / "MFE_Atualizada.xlsx")
            try:
                ws = resultado[atualizador_MFE.NOME_ABA]
                self.assertEqual(ws.max_row, 3)
                self.assertEqual(ws["G2"].value, "Administrativo")
                self.assertTrue(ws["G3"].value)
                self.assertEqual(ws["M3"].value, "Pessoa Sintética B")
                auditoria = resultado["Auditoria Classificação HTTP"]
                self.assertEqual(auditoria["F3"].value, "ML")
                self.assertGreater(auditoria["G3"].value, 0)
            finally:
                resultado.close()
            self.assertEqual(Path(config_manager.CONFIG_FILE).read_bytes(), hash_config)
            self.assertTrue(caminhos.recurso(classificacao_http.MODELO).is_file())
