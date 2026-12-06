import time

import requests

from config import settings

API_BASE = "https://api.opus.pro/v1/clips"
POLL_INTERVAL_S = 10
MIN_DURATION_S = 25
MAX_DURATION_S = 50


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.OPUS_CLIP_API_KEY}"}


def submit_vod(url: str) -> str:
    """Envia o VOD para a Opus Clip e retorna o job_id."""
    response = requests.post(API_BASE, json={"video_url": url}, headers=_headers(), timeout=30)
    response.raise_for_status()
    return response.json()["job_id"]


def poll_job(job_id: str, timeout_s: int = 300) -> list[dict]:
    """Consulta o job a cada 10s até ficar pronto; retorna clips por score desc."""
    deadline = time.monotonic() + timeout_s
    while True:
        response = requests.get(f"{API_BASE}/{job_id}", headers=_headers(), timeout=30)
        response.raise_for_status()
        body = response.json()
        if body["status"] == "done":
            return sorted(body["clips"], key=lambda c: c["score"], reverse=True)
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Opus Clip job {job_id} não terminou em {timeout_s}s")
        time.sleep(POLL_INTERVAL_S)


def get_clips(url: str, min_score: float = 60.0, max_clips: int = 3) -> list[dict]:
    """Submete o VOD e devolve até max_clips com score >= min_score e duração 25–50s."""
    job_id = submit_vod(url)
    clips = poll_job(job_id)
    selected = [
        c for c in clips
        if c["score"] >= min_score
        and MIN_DURATION_S <= (c["end"] - c["start"]) <= MAX_DURATION_S
    ]
    return selected[:max_clips]
