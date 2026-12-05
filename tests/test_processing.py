"""Testes para o módulo processing (ffmpeg_utils, captions, branding)."""

import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from processing import branding, captions, ffmpeg_utils


# ---------------------------------------------------------------------------
# ffmpeg_utils
# ---------------------------------------------------------------------------


def test_download_and_crop_creates_file(tmp_path, monkeypatch):
    """download_and_crop deve criar o arquivo de saída em CLIPS_DIR/channel/."""
    monkeypatch.setattr(ffmpeg_utils.settings, "CLIPS_DIR", str(tmp_path))

    with patch("processing.ffmpeg_utils.requests.get") as mock_get, \
         patch("processing.ffmpeg_utils.subprocess.run") as mock_run:

        with open("tests/fixtures/sample.mp4", "rb") as f:
            mock_get.return_value.content = f.read()
        mock_get.return_value.raise_for_status = MagicMock()

        # subprocess.run cria o arquivo de saída (simula FFmpeg)
        def _create_output(cmd, **kwargs):
            Path(cmd[-1]).touch()

        mock_run.side_effect = _create_output

        result = ffmpeg_utils.download_and_crop("http://cdn/clip.mp4", 0, 8, "games")

    assert Path(result).exists()
    assert "games" in result
    assert "processed_" in Path(result).name


# ---------------------------------------------------------------------------
# captions
# ---------------------------------------------------------------------------


def test_transcribe_returns_path_on_whisper_failure(tmp_path):
    """Se Whisper falhar, transcribe_and_burn devolve o vídeo original sem legenda."""
    with patch("processing.captions.whisper.load_model", side_effect=Exception("no audio")):
        result = captions.transcribe_and_burn("tests/fixtures/sample.mp4")
    assert result == "tests/fixtures/sample.mp4"


def test_transcribe_and_burn_creates_file(tmp_path):
    """transcribe_and_burn deve criar captioned_{name} quando Whisper funciona."""
    src = tmp_path / "sample.mp4"
    shutil.copy("tests/fixtures/sample.mp4", src)
    expected_out = str(tmp_path / "captioned_sample.mp4")

    mock_model = MagicMock()
    mock_model.transcribe.return_value = {
        "segments": [
            {"start": 0.0, "end": 3.0, "text": "Olá"},
            {"start": 3.0, "end": 6.0, "text": "mundo"},
        ]
    }

    with patch("processing.captions.whisper.load_model", return_value=mock_model), \
         patch("processing.captions.subprocess.run") as mock_run:

        def _create_output(cmd, **kwargs):
            Path(cmd[-1]).touch()

        mock_run.side_effect = _create_output

        result = captions.transcribe_and_burn(str(src))

    assert Path(result).exists()
    assert result == expected_out


# ---------------------------------------------------------------------------
# branding
# ---------------------------------------------------------------------------


def test_add_watermark_games_creates_file(tmp_path):
    """add_watermark deve criar watermarked_{name} para o canal 'games'."""
    src = tmp_path / "sample.mp4"
    shutil.copy("tests/fixtures/sample.mp4", src)
    expected_out = str(tmp_path / "watermarked_sample.mp4")

    with patch("processing.branding.subprocess.run") as mock_run:

        def _create_output(cmd, **kwargs):
            Path(cmd[-1]).touch()

        mock_run.side_effect = _create_output

        result = branding.add_watermark(str(src), "games")

    assert Path(result).exists()
    assert result == expected_out


def test_add_watermark_invalid_channel_raises():
    """add_watermark deve lançar ValueError para canal inválido."""
    with pytest.raises(ValueError):
        branding.add_watermark("tests/fixtures/sample.mp4", "invalido")


def test_add_watermark_missing_watermark_copies_video(tmp_path):
    """Se o PNG do watermark não existir, copia o vídeo para out_path sem erro."""
    src = tmp_path / "sample.mp4"
    shutil.copy("tests/fixtures/sample.mp4", src)

    with patch("processing.branding._PROJECT_ROOT", tmp_path):
        result = branding.add_watermark(str(src), "irl")

    assert Path(result).exists()
