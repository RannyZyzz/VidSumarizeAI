from __future__ import annotations

import pytest

from vidsummarize.summarizer import (
    SummaryError,
    build_generation_config,
    build_prompt,
    summarize,
)


class FakeModels:
    def __init__(self, text: str | None = None, error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.calls: list[dict] = []

    def generate_content(self, *, model: str, contents: str, config=None):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error:
            raise self.error

        class Response:
            pass

        response = Response()
        response.text = self.text
        return response


class FakeClient:
    def __init__(self, text: str | None = None, error: Exception | None = None) -> None:
        self.models = FakeModels(text, error)


def test_prompt_includes_instruction_and_transcript() -> None:
    prompt = build_prompt("fala original", "liste decisões")
    assert "liste decisões" in prompt
    assert "fala original" in prompt


def test_prompt_uses_default_instruction() -> None:
    prompt = build_prompt("fala", "  ")
    assert "resumo conciso em Markdown" in prompt


def test_summarize_returns_model_text() -> None:
    client = FakeClient("# Resumo")
    text = summarize("transcrição", "seja breve", api_key="k", model="gemini-3.5-flash-lite", client=client)
    assert text == "# Resumo"
    assert client.models.calls[0]["model"] == "gemini-3.5-flash-lite"
    assert "transcrição" in client.models.calls[0]["contents"]


def test_api_error_is_not_returned_as_summary() -> None:
    client = FakeClient(error=RuntimeError("403 API key not valid"))
    with pytest.raises(SummaryError, match="403 API key not valid"):
        summarize("transcrição", None, api_key="k", model="gemini-3.5-flash-lite", client=client)


def test_empty_response_is_an_error() -> None:
    client = FakeClient(text="  ")
    with pytest.raises(SummaryError, match="vazia"):
        summarize("transcrição", None, api_key="k", model="gemini-3.5-flash-lite", client=client)


def test_empty_transcript_is_not_sent() -> None:
    client = FakeClient("# Resumo")
    with pytest.raises(SummaryError, match="vazia"):
        summarize("  ", None, api_key="k", model="gemini-3.5-flash-lite", client=client)
    assert client.models.calls == []


def test_generation_config_uses_low_thinking() -> None:
    from google.genai import types

    config = build_generation_config()
    assert config.thinking_config.thinking_level == types.ThinkingLevel.LOW


def test_real_client_receives_key_and_config(monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel = object()
    seen: dict = {}

    class Models:
        def generate_content(self, *, model, contents, config=None):
            seen["model"] = model
            seen["config"] = config

            class Response:
                text = "resumo pronto"

            return Response()

    class Client:
        def __init__(self, api_key: str) -> None:
            seen["api_key"] = api_key
            self.models = Models()

    import google.genai as genai_module

    monkeypatch.setattr(genai_module, "Client", Client)
    monkeypatch.setattr("vidsummarize.summarizer.build_generation_config", lambda: sentinel)
    text = summarize("fala", None, api_key="segredo", model="gemini-3.5-flash-lite")
    assert text == "resumo pronto"
    assert seen["api_key"] == "segredo"
    assert seen["config"] is sentinel
    assert seen["model"] == "gemini-3.5-flash-lite"
