"""Utilitários FFmpeg: download e corte 9:16 de clips."""

import subprocess
import tempfile
from pathlib import Path

import requests

from config import settings


def download_and_crop(url: str, start: float, end: float, out_path: str) -> str:
    """Baixa o vídeo da URL, recorta para 9:16 (1080x1920) e salva em out_path.

    Args:
        url: URL do vídeo a baixar.
        start: segundo de início do clip (não usado no corte de aspect ratio,
               mas preservado para uso futuro).
        end: segundo de fim do clip.
        out_path: caminho de saída do arquivo processado.

    Returns:
        Caminho absoluto do arquivo de saída.
    """
    response = requests.get(url, stream=True)
    response.raise_for_status()

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp.write(response.content)
        tmp_path = tmp.name

    try:
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", tmp_path,
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-c:v", "libx264",
                "-preset", "fast",
                out_path,
            ],
            check=True,
            capture_output=True,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    return out_path
