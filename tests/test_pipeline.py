from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import pytest

from vidsummarize.config import KIND_AUDIO, KIND_TEXT, KIND_VIDEO
from vidsummarize.messages import success_label
from vidsummarize.pipeline import process_upload
from vidsummarize.summarizer import SummaryError


class FakeWhisper:
    def __init__(self, text: str = "texto falado") -> None:
        self.text = text
        self.calls = 0

    def transcribe(self, path: str, **kwargs):
        self.calls += 1
        return {"text": self.text}


class ExplodingWhisper:
    def transcribe(self, *args, **kwargs):
        raise AssertionError("não deveria transcrever")


class FakeModels:
    def __init__(self, text: str | None = "# Resumo", error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.calls: list[dict] = []

    def generate_content(self, *, model: str, contents: str, config=None):
        self.calls.append({"model": model, "contents": contents})
        if self.error:
            raise self.error

        class Response:
            pass

        response = Response()
        response.text = self.text
        return response


class FakeClient:
    def __init__(self, text: str | None = "# Resumo", error: Exception | None = None) -> None:
        self.models = FakeModels(text, error)


def _ffmpeg_ok(command: list[str]) -> subprocess.CompletedProcess[str]:
    Path(command[-1]).write_bytes(b"RIFFfake")
    return subprocess.CompletedProcess(command, 0, "", "")


def _ffmpeg_fail(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        command,
        1,
        "",
        "Invalid data found when processing input",
    )


def test_ffmpeg_failure_does_not_succeed_or_transcribe(settings, monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[Path] = []
    original = tempfile.mkdtemp

    def track(*args, **kwargs):
        path = original(*args, **kwargs)
        created.append(Path(path))
        return path

    monkeypatch.setattr("vidsummarize.pipeline.tempfile.mkdtemp", track)
    result = process_upload(
        filename="../../etc/passwd.mp4",
        data=b"nao-e-video",
        kind=KIND_VIDEO,
        instruction=None,
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=True,
        whisper_model=ExplodingWhisper(),
        ffmpeg_runner=_ffmpeg_fail,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is False
    assert result.stage == "audio"
    assert "Invalid data found when processing input" in (result.error or "")
    assert result.transcription is None
    assert result.summary is None
    assert result.summary_path is None
    assert success_label(ok=result.ok, has_summary=False) is None
    assert "Processamento concluído" not in (result.error or "")
    assert created
    assert all(not path.exists() for path in created)
    assert not any(settings.transcription_dir.glob("*")) if settings.transcription_dir.exists() else True
    assert not settings.summary_dir.exists() or not any(settings.summary_dir.glob("*"))


def test_gemini_failure_keeps_transcript_and_does_not_save_the_error(settings) -> None:
    client = FakeClient(error=RuntimeError("quota exceeded"))
    result = process_upload(
        filename="aula.mp4",
        data=b"video",
        kind=KIND_VIDEO,
        instruction="resuma",
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language="pt",
        summarize_enabled=True,
        whisper_model=FakeWhisper(),
        gemini_client=client,
        ffmpeg_runner=_ffmpeg_ok,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is False
    assert result.stage == "summary"
    assert result.transcription == "texto falado"
    assert result.summary is None
    assert result.summary_path is None
    assert "quota exceeded" in (result.error or "")
    assert result.transcription_path is not None
    saved = result.transcription_path.read_text(encoding="utf-8")
    assert saved == "texto falado"
    assert "quota exceeded" not in saved
    assert not settings.summary_dir.exists() or not any(settings.summary_dir.glob("*.md"))
    assert success_label(ok=result.ok, has_summary=bool(result.summary)) is None


def test_transcription_only_does_not_call_gemini(settings) -> None:
    client = FakeClient()
    result = process_upload(
        filename="audio.mp3",
        data=b"mp3",
        kind=KIND_AUDIO,
        instruction="ignore",
        settings=settings,
        api_key=None,
        whisper_model_size="tiny",
        whisper_language=None,
        summarize_enabled=False,
        whisper_model=FakeWhisper("só a fala"),
        gemini_client=client,
        ffmpeg_runner=_ffmpeg_ok,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is True
    assert result.summary is None
    assert result.transcription == "só a fala"
    assert client.models.calls == []
    assert success_label(ok=True, has_summary=False) == "Transcrição concluída!"
    assert result.transcription_path is not None
    assert result.transcription_path.parent == settings.transcription_dir.resolve()


def test_success_saves_transcript_and_summary(settings) -> None:
    result = process_upload(
        filename="aula final.mp4",
        data=b"video",
        kind=KIND_VIDEO,
        instruction=None,
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=True,
        whisper_model=FakeWhisper(),
        gemini_client=FakeClient("# Título"),
        ffmpeg_runner=_ffmpeg_ok,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is True
    assert success_label(ok=True, has_summary=True) == "Processamento concluído!"
    assert result.summary_path is not None
    assert result.summary_path.read_text(encoding="utf-8") == "# Título"
    assert result.transcription_path is not None
    assert result.summary_path.is_relative_to(settings.summary_dir.resolve())
    assert ".." not in result.summary_path.name


def test_text_mode_latin1_and_gemini_error_writes_nothing(settings) -> None:
    client = FakeClient(error=SummaryError("modelo indisponível"))
    result = process_upload(
        filename="notas.txt",
        data="café com leite".encode("latin-1"),
        kind=KIND_TEXT,
        instruction=None,
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=True,
        gemini_client=client,
    )
    assert result.ok is False
    assert result.summary_path is None
    assert result.transcription == "café com leite"
    assert "café com leite" in client.models.calls[0]["contents"]
    assert not settings.summary_dir.exists() or not any(settings.summary_dir.glob("*"))
    assert not settings.transcription_dir.exists() or not any(settings.transcription_dir.glob("*"))


def test_text_mode_success(settings) -> None:
    result = process_upload(
        filename="notas.txt",
        data="olá".encode("utf-8"),
        kind=KIND_TEXT,
        instruction="em tópicos",
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=True,
        gemini_client=FakeClient("- item"),
    )
    assert result.ok is True
    assert result.summary == "- item"
    assert result.summary_path is not None
    assert result.transcription_path is not None


def test_temp_dir_is_removed_after_success(settings, monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[Path] = []
    original = tempfile.mkdtemp

    def track(*args, **kwargs):
        path = original(*args, **kwargs)
        created.append(Path(path))
        return path

    monkeypatch.setattr("vidsummarize.pipeline.tempfile.mkdtemp", track)
    result = process_upload(
        filename="ok.mp4",
        data=b"video",
        kind=KIND_VIDEO,
        instruction=None,
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=False,
        whisper_model=FakeWhisper(),
        ffmpeg_runner=_ffmpeg_ok,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is True
    assert created
    assert all(not path.exists() for path in created)


def test_traversal_name_cannot_escape_output_dir(settings) -> None:
    result = process_upload(
        filename="../../etc/passwd.mp4",
        data=b"video",
        kind=KIND_VIDEO,
        instruction=None,
        settings=settings,
        api_key="test-key",
        whisper_model_size="small",
        whisper_language=None,
        summarize_enabled=False,
        whisper_model=FakeWhisper("seguro"),
        ffmpeg_runner=_ffmpeg_ok,
        ffmpeg_exe="ffmpeg",
    )
    assert result.ok is True
    assert result.transcription_path is not None
    assert result.transcription_path.parent == settings.transcription_dir.resolve()
    assert result.transcription_path.name == "passwd.txt"
