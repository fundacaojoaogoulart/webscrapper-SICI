"""Abre o coletor HTTP interativo preservando o comando original."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from sici.interface.iniciar_sici_http import iniciar

if __name__ == "__main__":
    raise SystemExit(iniciar())
