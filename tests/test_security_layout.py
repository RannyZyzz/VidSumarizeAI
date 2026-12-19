from __future__ import annotations

import subprocess
from pathlib import Path

from configurar_streamlit import STREAMLIT_CONFIG, write_streamlit_config

ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_does_not_bake_secrets() -> None:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY" not in text
    assert "requirements.txt" in text
    assert "torchvision" not in text
    assert "google-generativeai" not in text


def test_compose_has_no_obsolete_version_or_build_arg() -> None:
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "version:" not in text
    assert "args:" not in text
    assert "GEMINI_API_KEY" in text


def test_env_example_and_gitignore() -> None:
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=" in example
    assert "GEMINI_MODEL=gemini-3.5-flash-lite" in example
    assert "WHISPER_MODEL" in example
    assert "AIza" not in example
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore.splitlines()
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert ".env" in dockerignore


def test_env_file_is_not_tracked() -> None:
    tracked = subprocess.check_output(["git", "ls-files", ".env"], cwd=ROOT, text=True)
    assert tracked.strip() == ""


def test_source_tree_has_no_google_api_key_prefix() -> None:
    banned = "AI" + "zaSy"
    skip = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
    for path in ROOT.rglob("*"):
        if any(part in skip for part in path.parts) or not path.is_file():
            continue
        if path.name == ".env":
            continue
        if path.suffix.lower() not in {".py", ".md", ".yml", ".yaml", ".txt", ".toml", ".example"} and path.name not in {
            "Dockerfile",
            "LICENSE",
            ".env.example",
            ".gitignore",
            ".dockerignore",
        }:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert banned not in text, path


def test_streamlit_config_has_no_secret(tmp_path: Path) -> None:
    destination = write_streamlit_config(tmp_path / ".streamlit" / "config.toml")
    text = destination.read_text(encoding="utf-8")
    assert text == STREAMLIT_CONFIG
    assert "GEMINI" not in text
    assert "maxUploadSize = 1000" in text
    committed = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert committed == STREAMLIT_CONFIG
    assert not (tmp_path / ".streamlit" / "secrets.toml").exists()


def test_license_is_mit() -> None:
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in text
    assert "Ranniêr Reis" in text
