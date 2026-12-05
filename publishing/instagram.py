import time

import requests

from config import settings

MEDIA_URL = "https://graph.facebook.com/v18.0/me/media"
PUBLISH_URL = "https://graph.facebook.com/v18.0/me/media_publish"

MAX_RETRIES = 3
RETRY_WAIT = 3600  # 1 hour


def post_reel(video_path: str, caption: str, channel: str) -> str:
    """Posts a Reel to Instagram. Returns post_id (string)."""
    headers = {"Authorization": f"Bearer {settings.INSTAGRAM_ACCESS_TOKEN}"}

    for attempt in range(MAX_RETRIES):
        try:
            # Step 1: Create media container
            container_resp = requests.post(
                MEDIA_URL,
                headers=headers,
                params={
                    "video_url": video_path,
                    "media_type": "REELS",
                    "caption": caption,
                },
            )
            container_resp.raise_for_status()
            creation_id = container_resp.json()["id"]

            # Step 2: Publish the container
            publish_resp = requests.post(
                PUBLISH_URL,
                headers=headers,
                params={"creation_id": creation_id},
            )
            publish_resp.raise_for_status()
            post_id = publish_resp.json()["id"]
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

    raise RuntimeError("Instagram: número máximo de tentativas atingido")
