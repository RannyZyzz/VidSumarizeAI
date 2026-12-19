"""Orquestra extração, transcrição e resumo com limpeza garantida do temporário."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vidsummarize.audio import AudioExtractionError, extract_speech_audio
from vidsummarize.config import KIND_AUDIO, KIND_TEXT, KIND_VIDEO, KINDS, Settings
from vidsummarize.files import decode_text_bytes, sanitize_filename, save_text, write_bytes
from vidsummarize.summarizer import SummaryError, summarize
from vidsummarize.transcription import TranscriptionError, transcribe_audio


@dataclass
class ProcessResult:
    ok: bool
    transcription: str | None = None
    summary: str | None = None
    transcription_path: Path | None = None
    summary_path: Path | None = None
    error: str | None = None
    stage: str | None = None
    download_stem: str = "resultado"
    warnings: list[str] = field(default_factory=list)


def _cleanup(path: Path | None) -> None:
    if path is not None and path.exists():
        shutil.rmtree(path, ignore_errors=True)


def _store_text(
    directory: Path,
    stem: str,
    suffix: str,
    content: str,
    warnings: list[str],
) -> Path | None:
    try:
        return save_text(directory, stem, suffix, content)
    except OSError as exc:
        warnings.append(f"Não foi possível gravar o arquivo em disco: {exc}")
        return None


def process_upload(
    *,
    filename: str,
    data: bytes,
    kind: str,
    instruction: str | None,
    settings: Settings,
    api_key: str | None,
    whisper_model_size: str,
    whisper_language: str | None,
    summarize_enabled: bool,
    gemini_model: str | None = None,
    whisper_model: Any | None = None,
    gemini_client: Any | None = None,
    ffmpeg_runner: Any | None = None,
    ffmpeg_exe: str | None = None,
) -> ProcessResult:
    """Processa um upload. O diretório temporário é removido mesmo se houver falha."""

    if kind not in KINDS:
        return ProcessResult(ok=False, error=f"Modo desconhecido: {kind}.", stage="config")
    if not data:
        return ProcessResult(ok=False, error="O arquivo enviado está vazio.", stage="upload")

    model_name = gemini_model or settings.gemini_model
    default_suffix = {KIND_VIDEO: ".mp4", KIND_AUDIO: ".mp3", KIND_TEXT: ".txt"}[kind]
    download_stem = Path(sanitize_filename(filename, default_suffix=default_suffix)).stem or "arquivo"
    warnings: list[str] = []

    if summarize_enabled and not api_key:
        return ProcessResult(
            ok=False,
            error="Chave da API do Gemini não configurada.",
            stage="config",
            download_stem=download_stem,
        )

    if kind == KIND_TEXT:
        return _process_text(
            data=data,
            instruction=instruction,
            settings=settings,
            api_key=api_key,
            summarize_enabled=summarize_enabled,
            model_name=model_name,
            download_stem=download_stem,
            gemini_client=gemini_client,
            warnings=warnings,
        )

    workdir: Path | None = None
    try:
        workdir = Path(tempfile.mkdtemp(prefix="vidsum_"))
        source = write_bytes(workdir, filename, data, default_suffix=default_suffix)
        audio_path = extract_speech_audio(
            source,
            workdir,
            ffmpeg_exe=ffmpeg_exe,
            runner=ffmpeg_runner,
        )
        transcription = transcribe_audio(
            audio_path,
            model_size=whisper_model_size,
            language=whisper_language,
            model=whisper_model,
        )
    except AudioExtractionError as exc:
        return ProcessResult(
            ok=False,
            error=f"Falha ao extrair o áudio:\n{exc}",
            stage="audio",
            download_stem=download_stem,
        )
    except TranscriptionError as exc:
        return ProcessResult(
            ok=False,
            error=f"Falha ao transcrever o áudio:\n{exc}",
            stage="transcription",
            download_stem=download_stem,
        )
    except Exception as exc:
        return ProcessResult(
            ok=False,
            error=f"Falha inesperada:\n{exc}",
            stage="unexpected",
            download_stem=download_stem,
        )
    finally:
        _cleanup(workdir)

    transcription_path = _store_text(
        settings.transcription_dir, download_stem, ".txt", transcription, warnings
    )
    if not summarize_enabled:
        return ProcessResult(
            ok=True,
            transcription=transcription,
            transcription_path=transcription_path,
            download_stem=download_stem,
            warnings=warnings,
        )

    try:
        summary = summarize(
            transcription,
            instruction,
            api_key=api_key or "",
            model=model_name,
            client=gemini_client,
        )
    except SummaryError as exc:
        return ProcessResult(
            ok=False,
            transcription=transcription,
            transcription_path=transcription_path,
            error=f"Falha ao gerar o resumo:\n{exc}",
            stage="summary",
            download_stem=download_stem,
            warnings=warnings,
        )

    summary_path = _store_text(settings.summary_dir, download_stem, ".md", summary, warnings)
    return ProcessResult(
        ok=True,
        transcription=transcription,
        summary=summary,
        transcription_path=transcription_path,
        summary_path=summary_path,
        download_stem=download_stem,
        warnings=warnings,
    )


def _process_text(
    *,
    data: bytes,
    instruction: str | None,
    settings: Settings,
    api_key: str | None,
    summarize_enabled: bool,
    model_name: str,
    download_stem: str,
    gemini_client: Any | None,
    warnings: list[str],
) -> ProcessResult:
    transcription = decode_text_bytes(data).strip()
    if not transcription:
        return ProcessResult(
            ok=False,
            error="O arquivo de transcrição está vazio.",
            stage="upload",
            download_stem=download_stem,
        )
    if not summarize_enabled:
        path = _store_text(settings.transcription_dir, download_stem, ".txt", transcription, warnings)
        return ProcessResult(
            ok=True,
            transcription=transcription,
            transcription_path=path,
            download_stem=download_stem,
            warnings=warnings,
        )
    try:
        summary = summarize(
            transcription,
            instruction,
            api_key=api_key or "",
            model=model_name,
            client=gemini_client,
        )
    except SummaryError as exc:
        return ProcessResult(
            ok=False,
            transcription=transcription,
            error=f"Falha ao gerar o resumo:\n{exc}",
            stage="summary",
            download_stem=download_stem,
            warnings=warnings,
        )
    transcription_path = _store_text(
        settings.transcription_dir, download_stem, ".txt", transcription, warnings
    )
    summary_path = _store_text(settings.summary_dir, download_stem, ".md", summary, warnings)
    return ProcessResult(
        ok=True,
        transcription=transcription,
        summary=summary,
        transcription_path=transcription_path,
        summary_path=summary_path,
        download_stem=download_stem,
        warnings=warnings,
    )
