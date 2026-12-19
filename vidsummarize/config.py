"""Configuração lida do ambiente, sem gravar segredos em disco."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_WHISPER_MODEL = "small"
WHISPER_MODELS = ("tiny", "base", "small", "medium", "large", "turbo")

KIND_VIDEO = "video"
KIND_AUDIO = "audio"
KIND_TEXT = "text"
KINDS = (KIND_VIDEO, KIND_AUDIO, KIND_TEXT)

UPLOAD_TYPES = {
    KIND_VIDEO: ["mp4", "mkv", "avi", "mov", "webm"],
    KIND_AUDIO: ["mp3", "wav", "m4a"],
    KIND_TEXT: ["txt"],
}
DEFAULT_SUFFIX = {
    KIND_VIDEO: ".mp4",
    KIND_AUDIO: ".mp3",
    KIND_TEXT: ".txt",
}

_MODEL_NAME = re.compile(r"[A-Za-z0-9._-]{3,80}")
_LANGUAGE = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z]{2,8})?")


@dataclass(frozen=True)
class Settings:
    """Parâmetros de execução. A chave da API pode ficar vazia no modo BYOK."""

    gemini_api_key: str | None
    gemini_model: str
    whisper_model: str
    whisper_language: str | None
    transcription_dir: Path
    summary_dir: Path


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


def clean_model_name(value: str | None, fallback: str = DEFAULT_GEMINI_MODEL) -> str:
    candidate = _clean(value) or fallback
    if not _MODEL_NAME.fullmatch(candidate):
        raise ValueError(
            "GEMINI_MODEL inválido. Use letras, números, ponto, hífen ou sublinhado."
        )
    return candidate


def clean_whisper_model(value: str | None) -> str:
    candidate = _clean(value) or DEFAULT_WHISPER_MODEL
    if candidate not in WHISPER_MODELS:
        allowed = ", ".join(WHISPER_MODELS)
        raise ValueError(f"WHISPER_MODEL inválido: {candidate}. Use um de: {allowed}.")
    return candidate


def clean_language(value: str | None) -> str | None:
    candidate = _clean(value)
    if candidate is None:
        return None
    if not _LANGUAGE.fullmatch(candidate):
        raise ValueError(
            "WHISPER_LANGUAGE inválido. Use um código como pt, en ou pt-BR, ou deixe vazio."
        )
    return candidate


def load_settings() -> Settings:
    """Monta a configuração a partir das variáveis de ambiente."""

    return Settings(
        gemini_api_key=_clean(os.getenv("GEMINI_API_KEY")),
        gemini_model=clean_model_name(os.getenv("GEMINI_MODEL")),
        whisper_model=clean_whisper_model(os.getenv("WHISPER_MODEL")),
        whisper_language=clean_language(os.getenv("WHISPER_LANGUAGE")),
        transcription_dir=Path(os.getenv("TRANSCRIPTION_DIR", "transcricao")),
        summary_dir=Path(os.getenv("SUMMARY_DIR", "Resposta_IA")),
    )
