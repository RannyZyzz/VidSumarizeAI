"""Nomes seguros, decodificação de texto e gravação dentro de uma pasta."""

from __future__ import annotations

import re
from pathlib import Path

_ALLOWED_SUFFIXES = {
    ".mp4",
    ".mkv",
    ".avi",
    ".mov",
    ".webm",
    ".mpeg",
    ".mpg",
    ".flv",
    ".wmv",
    ".mp3",
    ".wav",
    ".m4a",
    ".txt",
    ".md",
}
_RESERVED_WINDOWS = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(name: str, *, default_suffix: str = "") -> str:
    """Reduz um nome enviado pelo usuário a um arquivo na pasta atual.

    Remove diretórios, bytes nulos e caracteres que permitiriam path traversal.
    """

    raw = (name or "").replace("\\", "/").replace("\x00", "")
    raw = raw.split("/")[-1]
    raw = re.sub(r"[\r\n\t]+", "", raw).strip()
    suffix = Path(raw).suffix.lower()
    stem = Path(raw).stem
    stem = re.sub(r"[^\w.-]+", "_", stem, flags=re.UNICODE)
    stem = re.sub(r"_+", "_", stem).strip("._")
    stem = stem[:80]
    if not stem or stem.upper() in _RESERVED_WINDOWS:
        stem = "arquivo"
    if default_suffix and not default_suffix.startswith("."):
        default_suffix = f".{default_suffix}"
    if suffix not in _ALLOWED_SUFFIXES:
        suffix = default_suffix if default_suffix in _ALLOWED_SUFFIXES else ""
    return f"{stem}{suffix}"


def decode_text_bytes(data: bytes) -> str:
    """Decodifica texto com UTF-8 e, se precisar, Latin-1.

    UTF-8 com BOM e UTF-16 com BOM são aceitos. Latin-1 cobre arquivos
    antigos do Windows sem derrubar a página.
    """

    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeError:
            pass
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def write_bytes(directory: Path, filename: str, data: bytes, *, default_suffix: str) -> Path:
    """Grava bytes em ``directory`` com nome higienizado."""

    directory.mkdir(parents=True, exist_ok=True)
    safe = sanitize_filename(filename, default_suffix=default_suffix)
    destination = (directory / safe).resolve()
    if destination.parent != directory.resolve():
        raise ValueError("Nome de arquivo inválido.")
    destination.write_bytes(data)
    return destination


def save_text(directory: Path, filename_stem: str, suffix: str, content: str) -> Path:
    """Grava texto UTF-8 sem permitir que o nome saia de ``directory``."""

    if suffix not in {".txt", ".md"}:
        raise ValueError("Extensão de saída inválida.")
    directory.mkdir(parents=True, exist_ok=True)
    safe = sanitize_filename(f"{filename_stem}{suffix}")
    if Path(safe).suffix != suffix:
        safe = f"{Path(safe).stem}{suffix}"
    destination = (directory / safe).resolve()
    if destination.parent != directory.resolve():
        raise ValueError("O nome do arquivo escapa da pasta de destino.")
    destination.write_text(content, encoding="utf-8")
    return destination
