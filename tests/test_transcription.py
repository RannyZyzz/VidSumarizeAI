from __future__ import annotations

from pathlib import Path

import pytest

from vidsummarize.transcription import TranscriptionError, cached_whisper_model, transcribe_audio


class FakeWhisper:
    def __init__(self, text: str = "  olá mundo  ") -> None:
        self.text = text
        self.calls: list[tuple[str, dict]] = []

    def transcribe(self, path: str, **kwargs):
        self.calls.append((path, kwargs))
        return {"text": self.text}


def test_transcribe_strips_text_and_passes_language(tmp_path: Path) -> None:
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"RIFFfake")
    model = FakeWhisper()
    text = transcribe_audio(audio, model_size="small", language="pt", model=model)
    assert text == "olá mundo"
    path, options = model.calls[0]
    assert path == str(audio)
    assert options["language"] == "pt"
    assert options["fp16"] is False


def test_transcribe_without_language_lets_whisper_detect(tmp_path: Path) -> None:
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"RIFFfake")
    model = FakeWhisper("texto")
    transcribe_audio(audio, model_size="tiny", language=None, model=model)
    assert "language" not in model.calls[0][1]


def test_empty_transcription_is_an_error(tmp_path: Path) -> None:
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"RIFFfake")
    with pytest.raises(TranscriptionError, match="vazia"):
        transcribe_audio(audio, model_size="small", model=FakeWhisper("   "))


def test_injected_model_does_not_load_whisper(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def explode(model_size: str):
        raise AssertionError(model_size)

    monkeypatch.setattr("vidsummarize.transcription.load_whisper_model", explode)
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"RIFFfake")
    assert transcribe_audio(audio, model_size="small", model=FakeWhisper("ok")) == "ok"


def test_whisper_model_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_load(model_size: str) -> dict[str, str]:
        calls.append(model_size)
        return {"size": model_size}

    monkeypatch.setattr("vidsummarize.transcription.load_whisper_model", fake_load)
    cached_whisper_model.clear()
    first = cached_whisper_model("tiny")
    second = cached_whisper_model("tiny")
    other = cached_whisper_model("base")
    assert first is second
    assert first == {"size": "tiny"}
    assert other == {"size": "base"}
    assert calls == ["tiny", "base"]
    cached_whisper_model.clear()
