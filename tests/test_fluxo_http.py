"""Integração da coleta HTTP com o contrato de entrada do MFE."""

from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import ANY, patch

import pandas as pd

from sici.extracao import fluxo_http


class FluxoHTTPTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.caminho = Path(self.pasta.name)
        patch_arquivo = patch.object(fluxo_http, "pasta_saida", return_value=self.caminho)
        patch_arquivo.start()
        self.addCleanup(patch_arquivo.stop)
        patch_frozen = patch.object(fluxo_http.sys, "frozen", False, create=True)
        patch_frozen.start()
        self.addCleanup(patch_frozen.stop)
        patch_coletor = patch.object(fluxo_http, "ColetorHTTP")
        self.classe_coletor = patch_coletor.start()
        self.addCleanup(patch_coletor.stop)
        self.coletor = self.classe_coletor.return_value
        self.coletor.orgaos = [{"orgao": "GBP", "status": "concluida"}]
        self.coletor.resultados = [{
            "órgão": "GBP", "escalão": "1º", "área": "Área",
            "cargo": "Cargo", "titular": "Pessoa",
            "competências": "Texto", "status_competencias": "concluida",
        }]

    def test_entrega_mesmo_esquema_do_selenium_sem_colunas_extras(self):
        eventos = []
        df, caminho = fluxo_http.coletar_extracao_http(progresso=eventos.append)

        self.classe_coletor.assert_called_once_with(progresso=ANY)
        self.coletor.coletar.assert_called_once_with(orgao=None, administracao="direta", trabalhadores=4)
        self.coletor.sessao.close.assert_called_once()
        self.assertEqual(
            list(df.columns),
            ["órgão", "escalão", "área", "cargo", "titular", "data_extracao"],
        )
        self.assertEqual(df.iloc[0]["titular"], "Pessoa")
        self.assertEqual(list(pd.read_excel(caminho).columns), list(df.columns))
        self.assertEqual(caminho.parent, self.caminho)
        diagnostico = next(self.caminho.glob("sici_http_diagnostico_*.jsonl"))
        registros = [json.loads(linha) for linha in diagnostico.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["evento"] for r in registros],
                         ["inicio", "salvamento_inicio", "salvamento_fim", "fluxo_fim"])
        self.assertEqual([e["evento"] for e in eventos], [r["evento"] for r in registros])
        self.assertNotIn("Pessoa", diagnostico.read_text(encoding="utf-8"))

    def test_falha_de_um_orgao_impede_salvamento(self):
        self.coletor.orgaos.append({"orgao": "SME", "status": "PARCIAL"})
        with self.assertRaisesRegex(RuntimeError, "incompleta"):
            fluxo_http.coletar_extracao_http()
        self.assertFalse(list(self.caminho.glob("*.xlsx")))
        self.coletor.sessao.close.assert_called_once()
        diagnostico = next(self.caminho.glob("sici_http_diagnostico_*.jsonl"))
        self.assertIn('"evento": "falha"', diagnostico.read_text(encoding="utf-8"))

    def test_excecao_na_coleta_nao_publica_extracao(self):
        self.coletor.coletar.side_effect = RuntimeError("Coleta incompleta")
        with self.assertRaisesRegex(RuntimeError, "Coleta incompleta"):
            fluxo_http.coletar_extracao_http()
        self.assertFalse(list(self.caminho.glob("*.xlsx")))
        self.coletor.sessao.close.assert_called_once()

    def test_coleta_vazia_ou_campo_ausente_impede_salvamento(self):
        self.coletor.resultados = []
        with self.assertRaisesRegex(RuntimeError, "sem registros"):
            fluxo_http.coletar_extracao_http()
        self.coletor.resultados = [{"órgão": "GBP", "escalão": "1º",
                                    "área": "Área", "cargo": "Cargo", "titular": None}]
        with self.assertRaisesRegex(RuntimeError, "ausentes"):
            fluxo_http.coletar_extracao_http()
        self.assertFalse(list(self.caminho.glob("*.xlsx")))


if __name__ == "__main__":
    unittest.main()
