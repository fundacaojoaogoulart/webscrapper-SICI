"""Contratos de recursos e saídas na execução Python e no PyInstaller."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sici.configuracao import caminhos


class CaminhosTest(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.raiz = Path(temporario.name)
        self.raiz_patch = patch.object(caminhos, "pasta_projeto", return_value=self.raiz)
        self.raiz_patch.start()
        self.addCleanup(self.raiz_patch.stop)
        congelado = patch.object(caminhos.sys, "frozen", False, create=True)
        congelado.start()
        self.addCleanup(congelado.stop)

    def criar(self, relativo):
        arquivo = self.raiz / relativo
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(b"recurso")
        return arquivo

    def test_python_resolve_recursos_nas_novas_pastas(self):
        for nome, destino in (
            ("MFE_Base.xlsx", "resources/templates/MFE_Base.xlsx"),
            ("model_fjg.pkl", "resources/models/legado/model_fjg.pkl"),
            ("modelo_http/modelo.pkl", "resources/models/http/modelo.pkl"),
        ):
            with self.subTest(nome=nome):
                self.assertEqual(caminhos.recurso(nome), self.criar(destino))

    def test_recurso_editavel_externo_tem_prioridade(self):
        self.criar("resources/templates/MFE_Base.xlsx")
        externo = self.criar("MFE_Base.xlsx")
        self.assertEqual(caminhos.recurso("MFE_Base.xlsx"), externo)

    def test_executavel_resolve_externo_e_embutido_com_prioridade_legada(self):
        externo = self.criar("modelo_http/modelo.pkl")
        interno = self.criar("_internal/modelo_http/modelo.pkl")
        with patch.object(caminhos.sys, "frozen", True), \
             patch.object(caminhos.sys, "executable", str(self.raiz / "SICI.exe")), \
             patch.object(caminhos.sys, "_MEIPASS", str(self.raiz / "_internal"), create=True):
            self.assertEqual(caminhos.recurso("modelo_http/modelo.pkl"), externo)
            self.assertEqual(caminhos.recurso("modelo_http/modelo.pkl", embutido_primeiro=True), interno)
            externo.unlink()
            self.assertEqual(caminhos.recurso("modelo_http/modelo.pkl"), interno)

    def test_saidas_python_separam_extracoes_resultados_e_logs(self):
        for tipo in ("extracoes", "resultados", "logs", "http"):
            self.assertEqual(caminhos.pasta_saida(tipo), self.raiz / "data" / tipo)
            self.assertTrue((self.raiz / "data" / tipo).is_dir())

    def test_saidas_executavel_preservam_contrato_de_distribuicao(self):
        with patch.object(caminhos.sys, "frozen", True), \
             patch.object(caminhos.sys, "executable", str(self.raiz / "SICI.exe")):
            for tipo in ("extracoes", "resultados", "logs"):
                self.assertEqual(caminhos.pasta_saida(tipo), self.raiz)
            self.assertEqual(caminhos.pasta_saida("http"), self.raiz / "resultados_http")
