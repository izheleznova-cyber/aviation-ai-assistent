import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Settings:
    """Конфигурация приложения, загружаемая из переменных окружения."""

    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_api_base: str | None = os.getenv("OPENAI_API_BASE") or None

    # Имена моделей можно настроить при необходимости.
    gpt_model: str = os.getenv("OPENAI_GPT_MODEL", "gpt-4o-mini")
    vision_model: str = os.getenv("OPENAI_VISION_MODEL", "gpt-4o-mini")
    tts_model: str = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
    stt_model: str = os.getenv("OPENAI_STT_MODEL", "whisper-1")
    image_model: str = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    default_voice: str = os.getenv("OPENAI_TTS_VOICE", "alloy")


settings = Settings()


