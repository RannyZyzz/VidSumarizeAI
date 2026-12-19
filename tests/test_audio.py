from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from vidsummarize.audio import AudioExtractionError, build_speech_command, extract_speech_audio


def test_command_is_speech_wav_not_high_bitrate_mp3(tmp_path: Path) -> None:
    destination = tmp_path / "saida.wav"
    command = build_speech_command("ffmpeg", tmp_path / "video.mp4", destination)
    assert command[0] == "ffmpeg"
    assert "-ac" in command and command[command.index("-ac") + 1] == "1"
    assert "-ar" in command and command[command.index("-ar") + 1] == "16000"
    assert "pcm_s16le" in command
    assert command[-1].endswith(".wav")
    assert "320k" not in command
    assert "-ab" not in command


def test_extract_returns_wav_and_surfaces_stderr(tmp_path: Path) -> None:
    source = tmp_path / "video.mp4"
    source.write_bytes(b"not a video")

    def fail(command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            command,
            1,
            stdout="",
            stderr="Error while decoding stream\nInvalid data found when processing input",
        )

    with pytest.raises(AudioExtractionError, match="Invalid data found when processing input"):
        extract_speech_audio(source, tmp_path, ffmpeg_exe="ffmpeg", runner=fail)


def test_extract_requires_output_file(tmp_path: Path) -> None:
    source = tmp_path / "video.mp4"
    source.write_bytes(b"video")

    def empty(command: list[str]) -> subprocess.CompletedProcess[str]:
        Path(command[-1]).write_bytes(b"")
        return subprocess.CompletedProcess(command, 0, "", "")

    with pytest.raises(AudioExtractionError, match="não gerou"):
        extract_speech_audio(source, tmp_path, ffmpeg_exe="ffmpeg", runner=empty)
