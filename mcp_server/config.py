import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    WIKIJS_URL = os.getenv("WIKIJS_URL", "").rstrip("/")
    WIKIJS_API_KEY = os.getenv("WIKIJS_API_KEY", "")
    WIKIJS_LOCALE = os.getenv("WIKIJS_LOCALE", "en")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
