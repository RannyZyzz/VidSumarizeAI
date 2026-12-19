from __future__ import annotations

from pathlib import Path

import pytest

from vidsummarize.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash-lite",
        whisper_model="small",
        whisper_language=None,
        transcription_dir=tmp_path / "transcricao",
        summary_dir=tmp_path / "Resposta_IA",
    )
