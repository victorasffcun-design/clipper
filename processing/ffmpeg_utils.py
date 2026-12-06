"""Utilitários FFmpeg: download e corte 9:16 de clips."""

import subprocess
import tempfile
from pathlib import Path

import requests

from config import settings


def download_and_crop(url: str, start: float, end: float, channel: str) -> str:
    """Baixa o vídeo da URL, recorta para 9:16 (1080x1920) e salva em CLIPS_DIR.

    O arquivo de saída é salvo em ``{CLIPS_DIR}/{channel}/processed_{tmp_name}``.

    Args:
        url: URL do vídeo a baixar.
        start: segundo de início do clip (preservado para uso futuro).
        end: segundo de fim do clip (preservado para uso futuro).
        channel: canal de destino (define o subdiretório de saída).

    Returns:
        Caminho do arquivo processado.
    """
    response = requests.get(url, stream=True, timeout=30)
    response.raise_for_status()

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp.write(response.content)
        tmp_path = tmp.name

    out_dir = Path(settings.CLIPS_DIR) / channel
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = str(out_dir / f"processed_{Path(tmp_path).name}")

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
