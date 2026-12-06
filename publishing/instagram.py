import time

import requests

from config import settings

MAX_RETRIES = 3
RETRY_WAIT = 3600  # 1 hour
POLL_INTERVAL = 15  # seconds
POLL_MAX = 20       # up to ~5 minutes


def _is_rate_limited(resp) -> bool:
    if resp.status_code == 429:
        return True
    if resp.status_code == 400:
        try:
            code = resp.json()["error"]["code"]
            return code in (4, 17, 32, 613)
        except Exception:
            pass
    return False


def post_reel(video_path: str, caption: str, channel: str) -> str:
    """Posts a Reel to Instagram. Returns post_id (string).
    video_path deve ser URL pública acessível pela Graph API.
    """
    ig_user_id = settings.IG_USER_ID
    media_url = f"https://graph.facebook.com/v18.0/{ig_user_id}/media"
    publish_url = f"https://graph.facebook.com/v18.0/{ig_user_id}/media_publish"

    headers = {"Authorization": f"Bearer {settings.INSTAGRAM_ACCESS_TOKEN}"}
    suffix = f" #{channel} #clip #shorts"
    caption_built = (caption + suffix)[:150]

    for attempt in range(MAX_RETRIES):
        try:
            # Step 1: Create media container
            container_resp = requests.post(
                media_url,
                headers=headers,
                params={
                    "video_url": video_path,
                    "media_type": "REELS",
                    "caption": caption_built,
                },
                timeout=30,
            )
            container_resp.raise_for_status()
            creation_id = container_resp.json()["id"]

            # Step 2: Poll until container status == FINISHED
            for _ in range(POLL_MAX):
                time.sleep(POLL_INTERVAL)
                poll_resp = requests.get(
                    f"https://graph.facebook.com/v18.0/{creation_id}",
                    params={
                        "fields": "status_code",
                        "access_token": settings.INSTAGRAM_ACCESS_TOKEN,
                    },
                    timeout=30,
                )
                poll_resp.raise_for_status()
                if poll_resp.json().get("status_code") == "FINISHED":
                    break

            # Step 3: Publish the container
            publish_resp = requests.post(
                publish_url,
                headers=headers,
                params={"creation_id": creation_id},
                timeout=30,
            )
            publish_resp.raise_for_status()
            post_id = publish_resp.json()["id"]
            return str(post_id)

        except requests.exceptions.HTTPError as exc:
            if (
                exc.response is not None
                and _is_rate_limited(exc.response)
                and attempt < MAX_RETRIES - 1
            ):
                time.sleep(RETRY_WAIT)
                continue
            raise

    raise RuntimeError("Instagram: número máximo de tentativas atingido")
