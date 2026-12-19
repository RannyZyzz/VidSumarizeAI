"""Gera a configuração do Streamlit sem gravar a chave da API."""

from __future__ import annotations

import os
from pathlib import Path

STREAMLIT_CONFIG = """\
[server]
maxUploadSize = 1000
headless = true
address = "0.0.0.0"
port = 8501

[browser]
gatherUsageStats = false
"""


def write_streamlit_config(destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(STREAMLIT_CONFIG, encoding="utf-8")
    return destination


def main() -> None:
    if os.getenv("GEMINI_API_KEY"):
        print("GEMINI_API_KEY foi detectada e ignorada. A chave não será gravada.")
    path = write_streamlit_config(Path(".streamlit") / "config.toml")
    print(f"Configuração gravada em {path}. Nenhum segredo foi armazenado.")


if __name__ == "__main__":
    main()
