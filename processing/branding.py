"""Branding: adiciona watermark do canal ao vídeo."""

import shutil
import subprocess
from pathlib import Path

VALID_CHANNELS = ["games", "irl", "ufc"]

# Raiz do projeto (um nível acima deste arquivo)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def add_watermark(video_path: str, channel: str) -> str:
    """Adiciona watermark do canal no canto superior direito do vídeo.

    O arquivo de saída é salvo em ``{dirname(video_path)}/watermarked_{basename(video_path)}``.
    Se o arquivo de watermark não existir, copia o vídeo para out_path sem sobreposição.

    Args:
        video_path: caminho do vídeo de entrada.
        channel: canal (``"games"``, ``"irl"`` ou ``"ufc"``).

    Returns:
        Caminho do vídeo com (ou sem) watermark.

    Raises:
        ValueError: se ``channel`` não for um dos canais válidos.
    """
    if channel not in VALID_CHANNELS:
        raise ValueError(
            f"Canal inválido: '{channel}'. Deve ser um de {VALID_CHANNELS}."
        )

    p = Path(video_path)
    out_path = str(p.parent / f"watermarked_{p.name}")

    watermark_path = _PROJECT_ROOT / "assets" / f"watermark_{channel}.png"

    if watermark_path.exists():
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", video_path,
                "-i", str(watermark_path),
                "-filter_complex", "overlay=W-w-20:20",
                "-c:a", "copy",
                out_path,
            ],
            check=True,
            capture_output=True,
        )
    else:
        # Watermark não disponível: copia vídeo sem alteração
        shutil.copy2(video_path, out_path)

    return out_path
