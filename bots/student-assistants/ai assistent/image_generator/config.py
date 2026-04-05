import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Settings:
    """Конфигурация бота‑генератора изображений."""

    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN_IMAGE", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_api_base: str | None = os.getenv("OPENAI_API_BASE") or None

    image_model: str = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")


settings = Settings()


