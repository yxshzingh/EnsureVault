import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("ensurevault")


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


class Settings:
    DB_HOST: str = os.getenv("DB_HOST") or "localhost"
    DB_PORT: int = int(os.getenv("DB_PORT") or "3306")
    DB_USER: str = os.getenv("DB_USER") or "root"
    DB_PASSWORD: str = os.getenv("DB_PASSWORD") or ""
    DB_NAME: str = os.getenv("DB_NAME") or "ensurevault"
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE") or "10")

    # Signs login sessions. Without one, a random key is used and everyone is
    # signed out whenever the server restarts.
    SECRET_KEY: str = os.getenv("SECRET_KEY") or ""
    SESSION_HOURS: int = 8
    # Turn on wherever the site is served over HTTPS.
    COOKIE_SECURE: bool = _flag("COOKIE_SECURE")

    # Optional. Without a key, claim reviews use built-in checks only.
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY") or ""
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"

    API_V1_PREFIX: str = "/api/v1"


settings = Settings()

if not settings.SECRET_KEY:
    settings.SECRET_KEY = secrets.token_urlsafe(48)
    logger.warning("SECRET_KEY is not set: using a temporary one, so logins end on restart.")
elif len(settings.SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 characters long.")
