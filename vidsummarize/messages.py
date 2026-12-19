"""Textos da interface. O sucesso só existe quando o processamento deu certo."""

from __future__ import annotations

from vidsummarize.config import KIND_TEXT

CANCEL_NOTICE = (
    "Cancelado. Nenhum arquivo foi salvo e nenhuma chamada ao Whisper ou ao Gemini foi feita."
)


def confirmation_text(kind: str, summarize: bool) -> str:
    if kind == KIND_TEXT:
        return (
            "A transcrição acima será enviada ao Gemini para gerar o resumo. "
            "Cancelar agora não salva arquivo nem chama a API. "
            "Depois da confirmação, a chamada segue até o fim: este botão não interrompe uma execução já iniciada."
        )
    if not summarize:
        return (
            "Somente a transcrição será feita, neste computador, sem enviar o texto ao Gemini. "
            "Cancelar agora não inicia o processamento e não grava arquivo. "
            "Depois da confirmação, a execução segue até o fim e não pode ser interrompida por este botão."
        )
    return (
        "O áudio será extraído e transcrito neste computador e, em seguida, o texto será enviado ao Gemini. "
        "Cancelar agora não inicia nada e não grava arquivo. "
        "Depois da confirmação, a execução segue até o fim e não pode ser interrompida por este botão."
    )


def success_label(*, ok: bool, has_summary: bool) -> str | None:
    if not ok:
        return None
    if has_summary:
        return "Processamento concluído!"
    return "Transcrição concluída!"
