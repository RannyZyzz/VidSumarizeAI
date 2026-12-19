"""Extração de áudio de fala com FFmpeg em 16 kHz mono."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class AudioExtractionError(RuntimeError):
    """A extração falhou. A mensagem conserva o stderr do FFmpeg."""


def resolve_ffmpeg(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
    except Exception as exc:
        system = shutil.which("ffmpeg")
        if system:
            return system
        raise AudioExtractionError(
            "FFmpeg não encontrado. Instale o ffmpeg ou o pacote imageio-ffmpeg."
        ) from exc
    try:
        return get_ffmpeg_exe()
    except Exception as exc:
        system = shutil.which("ffmpeg")
        if system:
            return system
        raise AudioExtractionError(f"Não foi possível localizar o FFmpeg: {exc}") from exc


def _default_runner(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )


def build_speech_command(ffmpeg_exe: str, source: Path, destination: Path) -> list[str]:
    """Comando para fala: PCM 16 kHz mono, sem o MP3 de 320 kbps."""

    return [
        ffmpeg_exe,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-i",
        str(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        "-map_chapters",
        "-1",
        "-y",
        str(destination),
    ]


def extract_speech_audio(
    source: Path,
    workdir: Path,
    *,
    ffmpeg_exe: str | None = None,
    runner: Runner | None = None,
) -> Path:
    """Converte ``source`` para WAV de fala dentro de ``workdir``."""

    workdir.mkdir(parents=True, exist_ok=True)
    descriptor, raw_name = tempfile.mkstemp(prefix="speech_", suffix=".wav", dir=workdir)
    os.close(descriptor)
    destination = Path(raw_name)
    command = build_speech_command(resolve_ffmpeg(ffmpeg_exe), source, destination)
    completed = (runner or _default_runner)(command)
    if completed.returncode != 0:
        stderr = (completed.stderr or "").strip() or "O FFmpeg falhou sem detalhar o erro."
        raise AudioExtractionError(stderr[-4000:])
    if not destination.is_file() or destination.stat().st_size == 0:
        raise AudioExtractionError("O FFmpeg não gerou um arquivo de áudio.")
    return destination
