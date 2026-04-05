import base64
import logging

import requests
from openai import AsyncOpenAI

from config import settings


logger = logging.getLogger(__name__)


# Предзаданные стили генерации изображений.
# Ключ — машинное имя стиля, значение — текстовое описание стиля.
STYLE_PRESETS: dict[str, str] = {
    "realistic": "Реалистичная фотография высокого качества, мягкий свет, естественные цвета",
    "3d": "Детализированный 3D-рендер, изометрия, мягкие тени, современный стиль",
    "flat": "Плоская минималистичная иллюстрация, векторный стиль, чистый фон",
    "sketch": "Чёрно-белый карандашный скетч, подчёркнутые контуры, минимум заливки",
    "cartoon": "Мультяшный стиль, яркие цвета, мягкие формы, дружественный характер",
}


def _build_client() -> AsyncOpenAI:
    if settings.openai_api_base:
        return AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_api_base)
    return AsyncOpenAI(api_key=settings.openai_api_key)


client = _build_client()


def build_image_prompt(object_text: str, style_key: str) -> str:
    """
    Собирает промпт для DALL‑E на основе выбранного стиля и описания объекта.
    """
    style_desc = STYLE_PRESETS.get(style_key, STYLE_PRESETS["realistic"])
    object_part = object_text.strip() or "объект по описанию пользователя"
    prompt = (
        f"{style_desc}. "
        f"Основной объект: {object_part}. "
        "Нейтральный или светлый фон, фокус на объекте, без лишнего текста и надписей."
    )
    return prompt


async def generate_image(object_text: str, style_key: str) -> bytes:
    """
    Генерирует изображение по описанию объекта и выбранному стилю.
    Возвращает байты изображения, готовые для отправки в Telegram.
    """
    prompt = build_image_prompt(object_text, style_key)
    logger.info(
        "image_generator: запрос генерации картинки, стиль=%s, промпт=%r",
        style_key,
        prompt[:200],
    )
    response = await client.images.generate(
        model=settings.image_model,
        prompt=prompt,
        size="1024x1024",
        n=1,
    )
    data = response.data[0]

    b64 = getattr(data, "b64_json", None)
    if b64:
        image_bytes = base64.b64decode(b64)
        logger.info("image_generator: картинка из base64, размер=%d байт", len(image_bytes))
        return image_bytes

    url = getattr(data, "url", None)
    if url:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        image_bytes = resp.content
        logger.info("image_generator: картинка скачана по URL, размер=%d байт", len(image_bytes))
        return image_bytes

    logger.error("image_generator: не удалось получить данные сгенерированного изображения")
    raise RuntimeError("Не удалось получить данные сгенерированного изображения.")


