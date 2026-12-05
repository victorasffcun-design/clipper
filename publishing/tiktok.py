import time

import requests

from config import settings

INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
PUBLISH_URL = "https://open.tiktokapis.com/v2/post/publish/video/publish/"

MAX_RETRIES = 3
RETRY_WAIT = 3600  # 1 hour


def post_video(video_path: str, caption: str, channel: str) -> str:
    """Posts a video to TikTok. Returns post_id (string)."""
    headers = {"Authorization": f"Bearer {settings.TIKTOK_ACCESS_TOKEN}"}
    suffix = f" #{channel} #clip #shorts"
    caption_built = (caption + suffix)[:150]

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
                    },
                    "source_info": {"source": "FILE_UPLOAD"},
                },
            )
            init_resp.raise_for_status()
            init_data = init_resp.json().get("data", {})
            upload_url = init_data["upload_url"]
            publish_id = init_data["publish_id"]

            # Step 2: Upload video file
            with open(video_path, "rb") as fh:
                video_bytes = fh.read()
            upload_resp = requests.put(upload_url, data=video_bytes)
            upload_resp.raise_for_status()

            # Step 3: Publish
            publish_resp = requests.post(
                PUBLISH_URL,
                headers=headers,
                json={"publish_id": publish_id},
            )
            publish_resp.raise_for_status()
            post_id = publish_resp.json().get("data", {}).get("post_id", publish_id)
            return str(post_id)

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
