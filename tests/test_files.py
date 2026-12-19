from __future__ import annotations

from pathlib import Path

import pytest

from vidsummarize.files import decode_text_bytes, sanitize_filename, save_text, write_bytes


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("aula.mp4", "aula.mp4"),
        ("../../etc/passwd.mp4", "passwd.mp4"),
        ("..\\..\\secret.mp3", "secret.mp3"),
        ("my video (1).mp4", "my_video_1.mp4"),
        ("..", "arquivo"),
        ("", "arquivo"),
        ("CON.txt", "arquivo.txt"),
        ("reunião final.txt", "reunião_final.txt"),
        ("nome\x00.mp4", "nome.mp4"),
        ("pasta/aninhada/video.mkv", "video.mkv"),
    ],
)
def test_sanitize_filename(raw: str, expected: str) -> None:
    assert sanitize_filename(raw) == expected


def test_write_bytes_stays_inside_directory(tmp_path: Path) -> None:
    path = write_bytes(tmp_path, "../../etc/passwd.mp4", b"data", default_suffix=".mp4")
    assert path.parent == tmp_path.resolve()
    assert path.name == "passwd.mp4"
    assert path.read_bytes() == b"data"


def test_save_text_rejects_escape(tmp_path: Path) -> None:
    path = save_text(tmp_path, "../../fora", ".md", "# ok")
    assert path.is_relative_to(tmp_path.resolve())
    assert path.read_text(encoding="utf-8") == "# ok"
    assert ".." not in path.name


def test_decode_utf8_bom() -> None:
    assert decode_text_bytes("\ufeffolá".encode("utf-8")) == "olá"


def test_decode_latin1_fallback() -> None:
    assert decode_text_bytes("café".encode("latin-1")) == "café"


def test_decode_utf16_bom() -> None:
    assert decode_text_bytes("resumo".encode("utf-16")) == "resumo"
