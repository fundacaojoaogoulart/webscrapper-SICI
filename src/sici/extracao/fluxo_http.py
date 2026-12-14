"""Integra a coleta HTTP ao fluxo existente de atualização do MFE."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from threading import Lock
import time

import pandas as pd

from sici.configuracao import config_manager
from sici.extracao.scraper_sici_http import CAMPOS, ColetorHTTP
from sici.configuracao.caminhos import pasta_saida


def coletar_extracao_http(progresso=None, orgao=None):
    """Coleta a administração direta e salva apenas dados completos; registra tempos por etapa."""
    pasta = pasta_saida("extracoes")
    diagnostico = pasta_saida("logs") / f"sici_http_diagnostico_{datetime.now():%Y%m%d_%H%M%S_%f}.jsonl"
    inicio = time.perf_counter()
    trava_log = Lock()
    with diagnostico.open("w", encoding="utf-8") as log:
        def avisar(evento):
            with trava_log:
                registro = {
                    "horario": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "segundos_desde_inicio": round(time.perf_counter() - inicio, 3),
                    **evento,
                }
                log.write(json.dumps(registro, ensure_ascii=False) + "\n")
                log.flush()
            if progresso is not None:
                progresso(evento)

        config = Path(config_manager.CONFIG_FILE)
        avisar({"evento": "inicio", "modo": "exe" if getattr(sys, "frozen", False) else "python",
               "python": sys.version.split()[0], "administracao": "direta", "orgao": orgao,
               "trabalhadores": 4,
               "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest() if config.exists() else None})
        coletor = ColetorHTTP(progresso=avisar)
        try:
            coletor.coletar(orgao=orgao, administracao="direta", trabalhadores=4)
            if not coletor.resultados:
                raise RuntimeError("Coleta HTTP concluída sem registros.")
            if not coletor.orgaos or any(orgao["status"] != "concluida" for orgao in coletor.orgaos):
                raise RuntimeError("Coleta HTTP incompleta; o MFE não será atualizado.")

            # As rotinas do MFE e de líderes recebem o mesmo esquema do Selenium.
            df = pd.DataFrame(coletor.resultados)
            ausentes = set(CAMPOS) - set(df.columns)
            if ausentes:
                raise RuntimeError(f"Coleta HTTP sem colunas obrigatórias: {sorted(ausentes)}")
            if df[CAMPOS].isna().any().any():
                raise RuntimeError("Coleta HTTP contém campos obrigatórios ausentes.")
            df = df[CAMPOS].copy()
            df["data_extracao"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            destino = pasta / f"sici_extracao_{datetime.now():%Y%m%d_%H%M%S_%f}.xlsx"
            avisar({"evento": "salvamento_inicio", "registros": len(df)})
            with tempfile.NamedTemporaryFile(dir=pasta, prefix=".sici_http_", suffix=".xlsx",
                                             delete=False) as temporario:
                rascunho = Path(temporario.name)
            try:
                df.to_excel(rascunho, index=False)
                rascunho.replace(destino)
            finally:
                rascunho.unlink(missing_ok=True)
            avisar({"evento": "salvamento_fim", "registros": len(df)})
            avisar({"evento": "fluxo_fim", "segundos": round(time.perf_counter() - inicio, 3)})
            return df, destino
        except (Exception, KeyboardInterrupt) as exc:
            avisar({"evento": "falha", "tipo_erro": type(exc).__name__, "mensagem": str(exc)})
            raise
        finally:
            coletor.sessao.close()
