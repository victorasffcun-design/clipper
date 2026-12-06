import math
import time

import requests

from config import settings

INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"

CHUNK_SIZE = 10485760  # 10 MB
MAX_RETRIES = 3
RETRY_WAIT = 3600  # 1 hour
POLL_MAX = 10
POLL_INTERVAL = 5


def post_video(video_path: str, caption: str, channel: str) -> str:
    """Posts a video to TikTok. Returns publish_id (string)."""
    headers = {"Authorization": f"Bearer {settings.TIKTOK_ACCESS_TOKEN}"}
    suffix = f" #{channel} #clip #shorts"
    caption_built = (caption + suffix)[:150]

    with open(video_path, "rb") as fh:
        video_bytes = fh.read()
    video_size = len(video_bytes)
    total_chunk_count = math.ceil(video_size / CHUNK_SIZE) or 1

    for attempt in range(MAX_RETRIES):
        try:
            # Step 1: Initialise upload
            init_resp = requests.post(
                INIT_URL,
                headers=headers,
                json={
                    "post_info": {
                        "title": caption_built,
                        "privacy_level": "PUBLIC_TO_EVERYONE",
                        "disable_duet": False,
                        "disable_comment": False,
                        "disable_stitch": False,
                    },
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": video_size,
                        "chunk_size": CHUNK_SIZE,
                        "total_chunk_count": total_chunk_count,
                    },
                },
                timeout=30,
            )
            init_resp.raise_for_status()
            init_data = init_resp.json().get("data", {})
            upload_url = init_data["upload_url"]
            publish_id = init_data["publish_id"]

            # Step 2: Upload video file
            upload_resp = requests.put(
                upload_url,
                data=video_bytes,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Range": f"bytes 0-{video_size - 1}/{video_size}",
                },
                timeout=30,
            )
            upload_resp.raise_for_status()

            # Step 3: Poll status until PUBLISH_COMPLETE
            for _ in range(POLL_MAX):
                time.sleep(POLL_INTERVAL)
                status_resp = requests.post(
                    STATUS_URL,
                    headers=headers,
                    json={"publish_id": publish_id},
                    timeout=30,
                )
                status_resp.raise_for_status()
                status = status_resp.json().get("data", {}).get("status", "")
                if status == "PUBLISH_COMPLETE":
                    return publish_id

            raise RuntimeError(f"TikTok: publish_id {publish_id} não completou em tempo")

        except requests.exceptions.HTTPError as exc:
            if (
                exc.response is not None
                and exc.response.status_code == 429
                and attempt < MAX_RETRIES - 1
            ):
                time.sleep(RETRY_WAIT)
                continue
            raise

    raise RuntimeError("TikTok: número máximo de tentativas atingido")
