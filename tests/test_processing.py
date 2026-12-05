"""Testes para o módulo processing (ffmpeg_utils, captions, branding)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from processing import branding, captions, ffmpeg_utils


# ---------------------------------------------------------------------------
# ffmpeg_utils
# ---------------------------------------------------------------------------


def test_download_and_crop_creates_file(tmp_path):
    """download_and_crop deve criar o arquivo de saída."""
    out = str(tmp_path / "out.mp4")

    with patch("processing.ffmpeg_utils.requests.get") as mock_get, \
         patch("processing.ffmpeg_utils.subprocess.run") as mock_run:

        # requests.get retorna o conteúdo do sample.mp4
        with open("tests/fixtures/sample.mp4", "rb") as f:
            mock_get.return_value.content = f.read()
        mock_get.return_value.raise_for_status = MagicMock()

        # subprocess.run cria o arquivo de saída (simula FFmpeg)
        def _create_output(cmd, **kwargs):
            Path(cmd[-1]).touch()

        mock_run.side_effect = _create_output

        result = ffmpeg_utils.download_and_crop("http://cdn/clip.mp4", 0, 8, out)

    assert Path(result).exists()


# ---------------------------------------------------------------------------
# captions
# ---------------------------------------------------------------------------


def test_transcribe_returns_path_on_whisper_failure(tmp_path):
    """Se Whisper falhar, transcribe_and_burn devolve o vídeo original sem legenda."""
    with patch("processing.captions.whisper.load_model", side_effect=Exception("no audio")):
        result = captions.transcribe_and_burn(
            "tests/fixtures/sample.mp4", str(tmp_path / "out.mp4")
        )
    assert result == "tests/fixtures/sample.mp4"


def test_transcribe_and_burn_creates_file(tmp_path):
    """transcribe_and_burn deve criar out_path quando Whisper funciona."""
    out = str(tmp_path / "out.mp4")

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

        result = captions.transcribe_and_burn("tests/fixtures/sample.mp4", out)

    assert Path(result).exists()
    assert result == out


# ---------------------------------------------------------------------------
# branding
# ---------------------------------------------------------------------------


def test_add_watermark_games_creates_file(tmp_path):
    """add_watermark deve criar o arquivo de saída para o canal 'games'."""
    out = str(tmp_path / "branded.mp4")

    with patch("processing.branding.subprocess.run") as mock_run:

        def _create_output(cmd, **kwargs):
            Path(cmd[-1]).touch()

        mock_run.side_effect = _create_output

        result = branding.add_watermark("tests/fixtures/sample.mp4", "games", out)

    assert Path(result).exists()


def test_add_watermark_invalid_channel_raises():
    """add_watermark deve lançar ValueError para canal inválido."""
    with pytest.raises(ValueError):
        branding.add_watermark("tests/fixtures/sample.mp4", "invalido", "/tmp/out.mp4")


def test_add_watermark_missing_watermark_copies_video(tmp_path):
    """Se o PNG do watermark não existir, copia o vídeo para out_path sem erro."""
    out = str(tmp_path / "out.mp4")

    with patch("processing.branding._PROJECT_ROOT", tmp_path):
        result = branding.add_watermark("tests/fixtures/sample.mp4", "irl", out)

    assert Path(result).exists()
