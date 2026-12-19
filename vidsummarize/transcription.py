"""Transcrição com Whisper. O modelo fica em cache entre execuções."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st


class TranscriptionError(RuntimeError):
    """A transcrição não pôde ser concluída."""


def load_whisper_model(model_size: str) -> Any:
    try:
        import whisper
    except ImportError as exc:
        raise TranscriptionError(
            "O pacote openai-whisper não está instalado neste ambiente."
        ) from exc
    try:
        return whisper.load_model(model_size)
    except Exception as exc:
        raise TranscriptionError(f"Não foi possível carregar o Whisper ({model_size}): {exc}") from exc


@st.cache_resource(show_spinner="Carregando o modelo Whisper. Isso ocorre uma vez por tamanho.")
def cached_whisper_model(model_size: str) -> Any:
    """Devolve o modelo já carregado quando o mesmo tamanho é pedido de novo."""

    return load_whisper_model(model_size)


def transcribe_audio(
    audio_path: Path,
    *,
    model_size: str,
    language: str | None = None,
    model: Any | None = None,
) -> str:
    """Transcreve ``audio_path``. ``model`` permite injetar um dublê nos testes."""

    if model is None:
        model = cached_whisper_model(model_size)
    options: dict[str, Any] = {"fp16": False}
    if language:
        options["language"] = language
    try:
        result = model.transcribe(str(audio_path), **options)
    except TranscriptionError:
        raise
    except Exception as exc:
        raise TranscriptionError(str(exc)) from exc
    text = ""
    if isinstance(result, dict):
        text = str(result.get("text") or "")
    text = text.strip()
    if not text:
        raise TranscriptionError("A transcrição voltou vazia.")
    return text
