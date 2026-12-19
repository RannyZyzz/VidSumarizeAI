"""Fluxo da interface: cancelar não processa e erro não vira sucesso."""

from __future__ import annotations

from pathlib import Path

import pytest

from vidsummarize.config import KIND_AUDIO, KIND_TEXT, KIND_VIDEO
from vidsummarize.messages import CANCEL_NOTICE
from vidsummarize.pipeline import ProcessResult

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"


def _prepare(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("WHISPER_MODEL", "tiny")
    monkeypatch.setenv("WHISPER_LANGUAGE", "")
    monkeypatch.setenv("TRANSCRIPTION_DIR", str(tmp_path / "transcricao"))
    monkeypatch.setenv("SUMMARY_DIR", str(tmp_path / "Resposta_IA"))


def _app():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(APP, default_timeout=15)


def _values(elements) -> list[str]:
    return [element.value for element in elements]


def test_cancel_text_mode_does_not_call_pipeline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)

    def fail_if_called(**kwargs):
        raise AssertionError(kwargs)

    monkeypatch.setattr("vidsummarize.pipeline.process_upload", fail_if_called)

    at = _app().run()
    assert not at.exception
    at.sidebar.text_input(key="byok_api_key").set_value("chave-da-sessao").run()
    at.selectbox(key="mode_label").set_value("📝 Importar apenas transcrição").run()
    at.file_uploader(key=f"upload_{KIND_TEXT}").upload(
        "notas.txt",
        "café".encode("latin-1"),
        "text/plain",
    ).run()
    assert any("café" in value for value in _values(at.code))
    at.button(key="start_processing").click().run()
    assert any("enviada ao Gemini" in value for value in _values(at.warning))
    assert not (tmp_path / "transcricao").exists()
    at.button(key="cancel_processing").click().run()
    assert any(value == CANCEL_NOTICE for value in _values(at.info))
    assert not _values(at.success)
    assert not any("Processamento concluído" in value for value in _values(at.success))
    assert not (tmp_path / "Resposta_IA").exists()
    assert not at.exception


def test_transcript_only_caption_shows_before_upload(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)
    at = _app().run()
    at.checkbox(key="only_transcript").set_value(True).run()
    captions = _values(at.caption)
    assert any("O Gemini não será chamado." in value for value in captions)
    assert not any("Instrução para o resumo" in value for value in _values(at.text_area))


def test_start_without_key_is_disabled_for_summary(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)
    at = _app().run()
    at.selectbox(key="mode_label").set_value("📝 Importar apenas transcrição").run()
    at.file_uploader(key=f"upload_{KIND_TEXT}").upload("notas.txt", b"texto", "text/plain").run()
    assert at.button(key="start_processing").disabled is True


def test_audio_error_is_shown_and_success_is_not(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)

    def fake_process(**kwargs):
        return ProcessResult(
            ok=False,
            error="Falha ao extrair o áudio:\nInvalid data found when processing input",
            stage="audio",
            download_stem="video",
        )

    monkeypatch.setattr("vidsummarize.pipeline.process_upload", fake_process)
    at = _app().run()
    at.sidebar.text_input(key="byok_api_key").set_value("chave-da-sessao").run()
    at.file_uploader(key=f"upload_{KIND_VIDEO}").upload("video.mp4", b"fake", "video/mp4").run()
    at.button(key="start_processing").click().run()
    at.button(key="confirm_processing").click().run()
    if at.session_state.get("pending_run"):
        at.run()
    joined = "\n".join(_values(at.error))
    assert "Invalid data found when processing input" in joined
    assert not _values(at.success)
    assert not any("Processamento concluído" in value for value in _values(at.markdown) + _values(at.success))
    assert at.download_button.len == 0
    assert not at.exception


def test_success_offers_downloads(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)
    calls: list[dict] = []

    def fake_process(**kwargs):
        calls.append(kwargs)
        return ProcessResult(
            ok=True,
            transcription="texto da fala",
            summary="# Resumo\n\nPontos.",
            download_stem="aula",
        )

    monkeypatch.setattr("vidsummarize.pipeline.process_upload", fake_process)
    at = _app().run()
    at.sidebar.text_input(key="byok_api_key").set_value("chave-da-sessao").run()
    at.file_uploader(key=f"upload_{KIND_VIDEO}").upload("aula.mp4", b"fake", "video/mp4").run()
    at.button(key="start_processing").click().run()
    at.button(key="confirm_processing").click().run()
    if at.session_state.get("pending_run"):
        at.run()
    assert _values(at.success) == ["Processamento concluído!"]
    labels = [button.label for button in at.download_button]
    assert "Baixar transcrição (.txt)" in labels
    assert "Baixar resumo (.md)" in labels
    assert calls[0]["api_key"] == "chave-da-sessao"
    assert calls[0]["summarize_enabled"] is True
    assert not (ROOT / ".streamlit" / "secrets.toml").exists()
    assert not at.exception


def test_summary_error_keeps_transcript_download(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)

    def fake_process(**kwargs):
        return ProcessResult(
            ok=False,
            transcription="texto da fala",
            error="Falha ao gerar o resumo:\nquota exceeded",
            stage="summary",
            download_stem="aula",
        )

    monkeypatch.setattr("vidsummarize.pipeline.process_upload", fake_process)
    at = _app().run()
    at.sidebar.text_input(key="byok_api_key").set_value("chave-da-sessao").run()
    at.file_uploader(key=f"upload_{KIND_VIDEO}").upload("aula.mp4", b"fake", "video/mp4").run()
    at.button(key="start_processing").click().run()
    at.button(key="confirm_processing").click().run()
    if at.session_state.get("pending_run"):
        at.run()
    assert "quota exceeded" in "\n".join(_values(at.error))
    assert not _values(at.success)
    assert [button.label for button in at.download_button] == ["Baixar transcrição (.txt)"]
    assert not at.exception


def test_transcript_only_confirmation_skips_gemini(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _prepare(monkeypatch, tmp_path)
    calls: list[dict] = []

    def fake_process(**kwargs):
        calls.append(kwargs)
        return ProcessResult(ok=True, transcription="só áudio", download_stem="faixa")

    monkeypatch.setattr("vidsummarize.pipeline.process_upload", fake_process)
    at = _app().run()
    at.selectbox(key="mode_label").set_value("🎵 Importar apenas áudio").run()
    at.checkbox(key="only_transcript").set_value(True).run()
    at.file_uploader(key=f"upload_{KIND_AUDIO}").upload("faixa.mp3", b"mp3", "audio/mpeg").run()
    at.button(key="start_processing").click().run()
    assert any("sem enviar o texto ao Gemini" in value for value in _values(at.warning))
    at.button(key="confirm_processing").click().run()
    if at.session_state.get("pending_run"):
        at.run()
    assert calls[0]["summarize_enabled"] is False
    assert calls[0]["api_key"] in (None, "")
    assert _values(at.success) == ["Transcrição concluída!"]
    assert [button.label for button in at.download_button] == ["Baixar transcrição (.txt)"]
    assert not at.exception
