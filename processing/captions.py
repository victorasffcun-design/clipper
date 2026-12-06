"""Legendas: transcrição Whisper e burn-in via FFmpeg."""

import subprocess
import tempfile
from pathlib import Path

try:
    import whisper as _whisper
except ImportError:
    _whisper = None


def _segments_to_srt(segments: list[dict]) -> str:
    """Converte segments do Whisper para formato SRT."""

    def fmt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines = []
    for i, seg in enumerate(segments, start=1):
        lines.append(str(i))
        lines.append(f"{fmt_time(seg['start'])} --> {fmt_time(seg['end'])}")
        lines.append(seg["text"].strip())
        lines.append("")
    return "\n".join(lines)


def transcribe_and_burn(video_path: str, lang: str = "pt") -> str:
    """Transcreve o vídeo com Whisper e faz burn-in das legendas via FFmpeg.

    O arquivo de saída é salvo em ``{dirname(video_path)}/captioned_{basename(video_path)}``.
    Se qualquer etapa falhar, retorna ``video_path`` original sem legenda.

    Args:
        video_path: caminho do vídeo de entrada.
        lang: código de idioma para o Whisper (padrão "pt").

    Returns:
        Caminho do vídeo com legendas, ou ``video_path`` em caso de erro.
    """
    p = Path(video_path)
    out_path = str(p.parent / f"captioned_{p.name}")

    try:
        if _whisper is None:
            return video_path
        model = _whisper.load_model("base")
        result = model.transcribe(video_path, language=lang)
        segments = result["segments"]

        srt_content = _segments_to_srt(segments)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".srt", delete=False, encoding="utf-8"
        ) as srt_file:
            srt_file.write(srt_content)
            srt_path = srt_file.name

        try:
            # Escapa barras invertidas no Windows para o filtro do FFmpeg
            srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", video_path,
                    "-vf",
                    f"subtitles={srt_escaped}:force_style='FontSize=24,Bold=1,Outline=1'",
                    "-c:a", "copy",
                    out_path,
                ],
                check=True,
                capture_output=True,
            )
        finally:
            Path(srt_path).unlink(missing_ok=True)

        return out_path

    except Exception:
        return video_path
