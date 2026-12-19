"""Resumo com o SDK oficial google-genai. Erros sobem como exceção."""

from __future__ import annotations

from typing import Any

DEFAULT_INSTRUCTION = "Com base na transcrição a seguir, crie um resumo conciso em Markdown."


class SummaryError(RuntimeError):
    """A chamada ao Gemini falhou ou devolveu texto vazio."""


def build_prompt(transcription: str, instruction: str | None) -> str:
    user_instruction = (instruction or "").strip() or DEFAULT_INSTRUCTION
    return (
        "**Instrução do usuário:**\n"
        f"{user_instruction}\n\n"
        "---\n\n"
        "**Texto da transcrição para análise:**\n"
        f"{transcription.strip()}\n"
    )


def build_generation_config() -> Any:
    """Pensamento baixo: resumos um pouco melhores que o mínimo, ainda rápidos."""

    from google.genai import types

    return types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(
            thinking_level=types.ThinkingLevel.LOW,
        )
    )


def summarize(
    transcription: str,
    instruction: str | None,
    *,
    api_key: str,
    model: str,
    client: Any | None = None,
) -> str:
    """Gera o resumo. Não devolve a mensagem de erro como se fosse o resumo."""

    if not transcription or not transcription.strip():
        raise SummaryError("Transcrição vazia. Nada foi enviado ao Gemini.")
    if not api_key:
        raise SummaryError("Chave da API do Gemini não configurada.")

    config = None
    if client is None:
        from google import genai

        client = genai.Client(api_key=api_key)
        config = build_generation_config()

    try:
        response = client.models.generate_content(
            model=model,
            contents=build_prompt(transcription, instruction),
            config=config,
        )
        text = response.text
    except SummaryError:
        raise
    except Exception as exc:
        raise SummaryError(str(exc)) from exc

    if text is None or not str(text).strip():
        raise SummaryError("O Gemini devolveu uma resposta vazia.")
    return str(text).strip()
