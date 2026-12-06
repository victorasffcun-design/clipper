import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.OPUS_CLIP_API_KEY = os.environ.get("OPUS_CLIP_API_KEY", "")
        self.TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
        self.TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
        self.TIKTOK_ACCESS_TOKEN = os.environ.get("TIKTOK_ACCESS_TOKEN", "")
        self.INSTAGRAM_ACCESS_TOKEN = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
        self.IG_USER_ID = os.environ.get("IG_USER_ID", "")
        self.DB_PATH = os.environ.get("DB_PATH", "./clipper.db")
        self.CLIPS_DIR = os.environ.get("CLIPS_DIR", "./clips")


settings = Settings()
