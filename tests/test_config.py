from __future__ import annotations

import pytest

from vidsummarize.config import (
    DEFAULT_GEMINI_MODEL,
    clean_language,
    clean_model_name,
    clean_whisper_model,
    load_settings,
)


def test_defaults_when_environment_is_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "WHISPER_MODEL",
        "WHISPER_LANGUAGE",
        "TRANSCRIPTION_DIR",
        "SUMMARY_DIR",
    ):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.gemini_api_key is None
    assert settings.gemini_model == DEFAULT_GEMINI_MODEL
    assert settings.whisper_model == "small"
    assert settings.whisper_language is None


def test_environment_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "  abc  ")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash")
    monkeypatch.setenv("WHISPER_MODEL", "tiny")
    monkeypatch.setenv("WHISPER_LANGUAGE", "pt")
    monkeypatch.setenv("TRANSCRIPTION_DIR", str(tmp_path / "txt"))
    monkeypatch.setenv("SUMMARY_DIR", str(tmp_path / "md"))
    settings = load_settings()
    assert settings.gemini_api_key == "abc"
    assert settings.gemini_model == "gemini-3.5-flash"
    assert settings.whisper_model == "tiny"
    assert settings.whisper_language == "pt"
    assert settings.transcription_dir == tmp_path / "txt"
    assert settings.summary_dir == tmp_path / "md"


def test_blank_api_key_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    assert load_settings().gemini_api_key is None


@pytest.mark.parametrize("value", ["", "  ", None])
def test_whisper_model_falls_back(value: str | None) -> None:
    assert clean_whisper_model(value) == "small"


def test_invalid_whisper_model_is_rejected() -> None:
    with pytest.raises(ValueError, match="WHISPER_MODEL"):
        clean_whisper_model("enorme")


def test_invalid_language_is_rejected() -> None:
    with pytest.raises(ValueError, match="WHISPER_LANGUAGE"):
        clean_language("../pt")


def test_invalid_model_name_is_rejected() -> None:
    with pytest.raises(ValueError, match="GEMINI_MODEL"):
        clean_model_name("modelo com espaço")
