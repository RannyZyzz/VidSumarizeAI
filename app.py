"""Interface Streamlit do VidSumarizeAI."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from vidsummarize import pipeline
from vidsummarize.config import (
    DEFAULT_SUFFIX,
    KIND_AUDIO,
    KIND_TEXT,
    KIND_VIDEO,
    UPLOAD_TYPES,
    WHISPER_MODELS,
    Settings,
    clean_model_name,
    load_settings,
)
from vidsummarize.files import decode_text_bytes, sanitize_filename
from vidsummarize.messages import CANCEL_NOTICE, confirmation_text, success_label
from vidsummarize.pipeline import ProcessResult

MODE_LABELS = {
    KIND_VIDEO: "📽️ Processar vídeo do início ao fim",
    KIND_AUDIO: "🎵 Importar apenas áudio",
    KIND_TEXT: "📝 Importar apenas transcrição",
}
_LABEL_TO_KIND = {label: kind for kind, label in MODE_LABELS.items()}

_LANGUAGE_OPTIONS = {
    "Detectar automaticamente": None,
    "Português": "pt",
    "Inglês": "en",
    "Espanhol": "es",
    "Francês": "fr",
    "Alemão": "de",
    "Italiano": "it",
}


def _init_state() -> None:
    defaults = {
        "awaiting_confirm": False,
        "pending_run": False,
        "notice": None,
        "result": None,
        "file_token": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _secret_key() -> str | None:
    try:
        value = st.secrets.get("GEMINI_API_KEY", None)
    except Exception:
        return None
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _language_labels(current: str | None) -> dict[str, str | None]:
    options = dict(_LANGUAGE_OPTIONS)
    if current and current not in options.values():
        options[f"Código: {current}"] = current
    return options


def _render_sidebar(
    settings: Settings,
) -> tuple[str | None, str, str, str | None, str | None]:
    with st.sidebar:
        st.header("Configuração")
        st.caption(
            "A chave digitada aqui fica só na memória desta sessão. "
            "Ela não é gravada em disco nem entra na imagem Docker."
        )
        if settings.gemini_api_key:
            st.caption("Há uma GEMINI_API_KEY no ambiente. O campo abaixo tem prioridade se for preenchido.")
        typed_key = st.text_input(
            "Chave da API Gemini",
            type="password",
            key="byok_api_key",
            help="Opcional quando a variável GEMINI_API_KEY já existe. Nada é escrito em .env.",
        )
        if "gemini_model_input" not in st.session_state:
            st.session_state.gemini_model_input = settings.gemini_model
        raw_model = st.text_input("Modelo Gemini", key="gemini_model_input")
        if "whisper_model_choice" not in st.session_state:
            st.session_state.whisper_model_choice = settings.whisper_model
        whisper_model = st.selectbox(
            "Modelo Whisper",
            list(WHISPER_MODELS),
            key="whisper_model_choice",
        )
        languages = _language_labels(settings.whisper_language)
        if "whisper_language_choice" not in st.session_state:
            current = settings.whisper_language
            label = next((name for name, code in languages.items() if code == current), "Detectar automaticamente")
            st.session_state.whisper_language_choice = label
        language_label = st.selectbox(
            "Idioma da fala",
            list(languages),
            key="whisper_language_choice",
        )
    api_key = typed_key.strip() or settings.gemini_api_key or _secret_key()
    try:
        gemini_model = clean_model_name(raw_model, settings.gemini_model)
        model_error = None
    except ValueError as exc:
        gemini_model = settings.gemini_model
        model_error = str(exc)
    if model_error:
        st.sidebar.error(model_error)
    return api_key, gemini_model, whisper_model, languages[language_label], model_error


def _render_result(result: ProcessResult) -> None:
    label = success_label(ok=result.ok, has_summary=bool(result.summary))
    if label:
        st.success(label)
    elif result.error:
        st.error(result.error)
    for warning in result.warnings:
        st.warning(warning)
    if result.transcription:
        st.markdown("### Transcrição")
        st.code(result.transcription, language="text")
        st.download_button(
            "Baixar transcrição (.txt)",
            data=result.transcription,
            file_name=f"{result.download_stem}.txt",
            mime="text/plain",
            key="download_transcription",
        )
        if result.transcription_path:
            st.caption(f"Cópia salva em `{result.transcription_path}`.")
    if result.summary:
        st.markdown("### Resumo")
        st.markdown(result.summary)
        st.download_button(
            "Baixar resumo (.md)",
            data=result.summary,
            file_name=f"{result.download_stem}.md",
            mime="text/markdown",
            key="download_summary",
        )
        if result.summary_path:
            st.caption(f"Cópia salva em `{result.summary_path}`.")


def main() -> None:
    st.set_page_config(page_title="VidSumarizeAI", page_icon="🎧", layout="centered")
    _init_state()
    try:
        settings = load_settings()
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    st.title("VidSumarizeAI")
    st.caption(
        "Extraia o áudio, transcreva com Whisper e, se quiser, resuma com o Gemini. "
        "O resumo envia o texto da transcrição para a API do Google. "
        "O áudio temporário é apagado ao final."
    )

    api_key, gemini_model, whisper_model, language, model_error = _render_sidebar(settings)

    kind = _LABEL_TO_KIND[
        st.selectbox("Selecione o modo de operação", list(MODE_LABELS.values()), key="mode_label")
    ]
    only_transcript = False
    if kind != KIND_TEXT:
        only_transcript = st.checkbox(
            "Somente transcrição (não enviar nada ao Gemini)",
            key="only_transcript",
        )
    summarize_enabled = kind == KIND_TEXT or not only_transcript
    instruction = None
    if summarize_enabled:
        instruction = st.text_area(
            "Instrução para o resumo (opcional)",
            height=100,
            key="instruction",
            placeholder="Ex.: resuma em tópicos e destaque decisões.",
        )

    uploaded = st.file_uploader(
        "Envie o arquivo",
        type=UPLOAD_TYPES[kind],
        key=f"upload_{kind}",
    )
    token = None if uploaded is None else f"{uploaded.name}:{uploaded.size}"
    if st.session_state.file_token != token:
        st.session_state.file_token = token
        st.session_state.awaiting_confirm = False
        st.session_state.pending_run = False
        st.session_state.result = None
        st.session_state.notice = None

    preview = ""
    if uploaded is not None and kind == KIND_TEXT:
        preview = decode_text_bytes(uploaded.getvalue())
        st.markdown("### Pré-visualização")
        st.code(preview, language="text")
        st.caption("A pré-visualização não grava arquivo nem chama o Gemini.")

    detail = f"Whisper: `{whisper_model}`."
    if language:
        detail += f" Idioma: `{language}`."
    else:
        detail += " Idioma: detecção automática."
    if summarize_enabled:
        detail += f" Gemini: `{gemini_model}`."
    else:
        detail += " O Gemini não será chamado."
    st.caption(detail)

    if st.session_state.pending_run:
        st.session_state.pending_run = False
        if uploaded is None:
            st.session_state.result = ProcessResult(
                ok=False,
                error="Nenhum arquivo foi enviado.",
                stage="upload",
            )
        else:
            with st.spinner("Processando. Esta etapa segue até o fim."):
                try:
                    st.session_state.result = pipeline.process_upload(
                        filename=uploaded.name,
                        data=uploaded.getvalue(),
                        kind=kind,
                        instruction=instruction,
                        settings=settings,
                        api_key=api_key,
                        whisper_model_size=whisper_model,
                        whisper_language=language,
                        summarize_enabled=summarize_enabled,
                        gemini_model=gemini_model,
                    )
                except Exception as exc:
                    st.session_state.result = ProcessResult(
                        ok=False,
                        error=f"Falha inesperada:\n{exc}",
                        stage="unexpected",
                        download_stem=Path(
                            sanitize_filename(uploaded.name, default_suffix=DEFAULT_SUFFIX[kind])
                        ).stem
                        or "arquivo",
                    )

    if uploaded is None:
        st.info("Escolha um arquivo. Nada é processado até você confirmar.")
    else:
        empty = uploaded.size == 0 or (kind == KIND_TEXT and not preview.strip())
        start_disabled = bool(model_error) or empty or (summarize_enabled and not api_key)
        if empty:
            st.warning("O arquivo enviado está vazio.")
        elif summarize_enabled and not api_key:
            st.info("Informe a chave do Gemini na barra lateral ou defina GEMINI_API_KEY para gerar o resumo.")
        safe_name = sanitize_filename(uploaded.name, default_suffix=DEFAULT_SUFFIX[kind])
        st.caption(f"Nome usado no processamento: `{safe_name}`.")

        if not st.session_state.awaiting_confirm:
            if st.button("Iniciar", key="start_processing", disabled=start_disabled, type="primary"):
                st.session_state.awaiting_confirm = True
                st.session_state.notice = None
                st.session_state.result = None
                st.rerun()
        else:
            st.warning(confirmation_text(kind, summarize_enabled))
            column_confirm, column_cancel = st.columns(2)
            if column_confirm.button("Confirmar", key="confirm_processing", type="primary"):
                st.session_state.awaiting_confirm = False
                st.session_state.pending_run = True
                st.session_state.notice = None
                st.rerun()
            if column_cancel.button("Cancelar", key="cancel_processing"):
                st.session_state.awaiting_confirm = False
                st.session_state.pending_run = False
                st.session_state.notice = CANCEL_NOTICE
                st.rerun()

    if st.session_state.notice and not st.session_state.awaiting_confirm:
        st.info(st.session_state.notice)
    if st.session_state.result is not None:
        _render_result(st.session_state.result)


if __name__ == "__main__":
    main()
