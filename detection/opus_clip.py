import time

import requests

from config import settings

API_BASE = "https://api.opus.pro"
POLL_INTERVAL_S = 15
MIN_DURATION_MS = 25_000
MAX_DURATION_MS = 50_000


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.OPUS_CLIP_API_KEY}"}


def submit_vod(url: str) -> str:
    """Envia o VOD para a Opus Clip e retorna o projectId."""
    response = requests.post(
        f"{API_BASE}/api/clip-projects",
        json={"videoUrl": url},
        headers=_headers(),
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["projectId"]


def poll_project(project_id: str, timeout_s: int = 600) -> None:
    """Aguarda o projeto concluir; levanta TimeoutError ou RuntimeError se travar."""
    deadline = time.monotonic() + timeout_s
    while True:
        response = requests.get(
            f"{API_BASE}/api/clip-projects/{project_id}",
            headers=_headers(),
            timeout=30,
        )
        response.raise_for_status()
        body = response.json()
        stage = body.get("stage", "")
        if stage == "COMPLETE":
            return
        if stage == "STALLED":
            raise RuntimeError(f"Opus Clip projeto {project_id} travado (STALLED)")
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Opus Clip projeto {project_id} não terminou em {timeout_s}s (stage={stage})"
            )
        time.sleep(POLL_INTERVAL_S)


def fetch_clips(project_id: str) -> list[dict]:
    """Retorna todos os clips exportáveis do projeto."""
    response = requests.get(
        f"{API_BASE}/api/exportable-clips",
        params={"q": "findByProjectId", "projectId": project_id, "pageSize": 20},
        headers=_headers(),
        timeout=30,
    )
    response.raise_for_status()
    body = response.json()
    return body["data"] if isinstance(body, dict) else body


def get_clips(url: str, max_clips: int = 3) -> list[dict]:
    """Submete o VOD e devolve até max_clips com duração 25–50s, no formato esperado pelo runner."""
    project_id = submit_vod(url)
    poll_project(project_id)
    raw = fetch_clips(project_id)

    result = []
    for i, clip in enumerate(raw):
        dur_ms = clip.get("durationMs", 0)
        if not (MIN_DURATION_MS <= dur_ms <= MAX_DURATION_MS):
            continue
        # timeRanges está em ms (apesar do nome); converte para segundos
        time_ranges = clip.get("timeRanges") or []
        start_s = time_ranges[0][0] / 1000 if time_ranges else 0.0
        end_s = time_ranges[0][1] / 1000 if time_ranges else dur_ms / 1000
        result.append(
            {
                "download_url": clip.get("uriForExport", ""),
                "score": 100 - i * 10,  # Opus Clip retorna por relevância; ranking vira score proxy
                "title": clip.get("title") or f"Clip {i + 1}",
                "start": start_s,
                "end": end_s,
            }
        )
        if len(result) >= max_clips:
            break

    return result
