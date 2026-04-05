import base64
import json
import logging
from io import BytesIO
from typing import Any, Dict, List

import requests
from openai import AsyncOpenAI
from pypdf import PdfReader

from config import settings
from utils.file_utils import is_pdf
from utils.prompts import (
    GENERAL_ASSISTANT_SYSTEM_PROMPT_RU,
    GENERAL_IMAGE_EXPLANATION_PROMPT_RU,
    IMAGE_PROMPT_TEMPLATE_RU,
    TEXT_DOCUMENT_ANALYSIS_PROMPT_RU,
    VISION_ANALYSIS_PROMPT_RU,
)


logger = logging.getLogger(__name__)


def _build_client() -> AsyncOpenAI:
    if settings.openai_api_base:
        return AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_api_base)
    return AsyncOpenAI(api_key=settings.openai_api_key)


client = _build_client()


def _safe_parse_analysis_json(raw_text: str) -> Dict[str, Any]:
    """
    Пытается распарсить вывод модели как JSON и обеспечить наличие обязательных ключей.
    Если парсинг не удался, оборачивает исходный текст в структуру по умолчанию.
    """
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        data = {"summary": raw_text, "key_points": [], "risks": [], "recommendations": []}

    summary = data.get("summary") or ""
    key_points = data.get("key_points") or []
    risks = data.get("risks") or []
    recommendations = data.get("recommendations") or []

    if not isinstance(key_points, list):
        key_points = [str(key_points)]
    if not isinstance(risks, list):
        risks = [str(risks)]
    if not isinstance(recommendations, list):
        recommendations = [str(recommendations)]

    return {
        "summary": str(summary),
        "key_points": [str(v) for v in key_points],
        "risks": [str(v) for v in risks],
        "recommendations": [str(v) for v in recommendations],
    }


async def _analyze_pdf_bytes(pdf_bytes: bytes) -> Dict[str, Any]:
    """
    Извлекает текст из PDF и анализирует его с помощью обычной GPT-модели.
    """
    logger.info("Начало анализа PDF-документа")
    reader = PdfReader(BytesIO(pdf_bytes))
    pages_text: List[str] = []
    for page in reader.pages[:5]:
        try:
            pages_text.append(page.extract_text() or "")
        except Exception:
            continue

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        full_text = "Не удалось извлечь текст из PDF-документа. Опиши общую структуру и возможные риски."

    completion = await client.chat.completions.create(
        model=settings.gpt_model,
        messages=[
            {"role": "system", "content": TEXT_DOCUMENT_ANALYSIS_PROMPT_RU},
            {"role": "user", "content": full_text},
        ],
        temperature=0.2,
    )
    raw_text = completion.choices[0].message.content or ""
    logger.info("Анализ PDF завершён, длина ответа модели=%d", len(raw_text))
    return _safe_parse_analysis_json(raw_text)


async def _analyze_image_bytes(image_bytes: bytes) -> Dict[str, Any]:
    """
    Анализирует изображение документа с помощью GPT с возможностями зрения.
    """
    logger.info("Начало анализа изображения документа (Vision)")
    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    image_url = f"data:image/png;base64,{b64_image}"

    completion = await client.chat.completions.create(
        model=settings.vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": VISION_ANALYSIS_PROMPT_RU},
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    },
                ],
            }
        ],
        temperature=0.1,
    )
    raw_text = completion.choices[0].message.content or ""
    logger.info("Анализ изображения завершён, длина ответа модели=%d", len(raw_text))
    return _safe_parse_analysis_json(raw_text)


async def explain_image(image_bytes: bytes, user_question: str | None = None) -> str:
    """
    Общее объяснение содержимого изображения (не только документов).
    Используется, когда пользователь просит «объясни, что на фото» и подобные запросы.
    """
    logger.info("Общее объяснение изображения, вопрос=%r", (user_question or "")[:200])
    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    image_url = f"data:image/png;base64,{b64_image}"

    system_prompt = GENERAL_IMAGE_EXPLANATION_PROMPT_RU
    question_text = user_question or "Опиши, что изображено на этом изображении."

    completion = await client.chat.completions.create(
        model=settings.vision_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": question_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    },
                ],
            },
        ],
        temperature=0.4,
    )

    text = completion.choices[0].message.content or ""
    logger.info("Объяснение изображения получено, длина=%d", len(text))
    return text


async def analyze_document(image_or_pdf_bytes: bytes) -> Dict[str, Any]:
    """
    Анализирует PDF или изображение документа и возвращает структурированный JSON:
    {
      "summary": "...",
      "key_points": [...],
      "risks": [...],
      "recommendations": [...]
    }
    """
    if is_pdf(image_or_pdf_bytes):
        logger.info("analyze_document: определён тип PDF")
        return await _analyze_pdf_bytes(image_or_pdf_bytes)
    logger.info("analyze_document: определён тип IMAGE")
    return await _analyze_image_bytes(image_or_pdf_bytes)


async def chat_answer(user_text: str) -> str:
    """
    Универсальный текстовый ответ от GPT.
    """
    logger.info("Запрос к GPT: длина текста=%d", len(user_text))
    completion = await client.chat.completions.create(
        model=settings.gpt_model,
        messages=[
            {"role": "system", "content": GENERAL_ASSISTANT_SYSTEM_PROMPT_RU},
            {"role": "user", "content": user_text},
        ],
        temperature=0.5,
    )
    text = completion.choices[0].message.content or ""
    logger.info("Ответ GPT получен, длина=%d", len(text))
    return text


async def generate_voice_answer(text: str) -> bytes:
    """
    Генерирует голосовой (TTS) ответ в виде байтов MP3 с помощью OpenAI TTS.
    """
    logger.info("Запрос TTS, длина текста=%d", len(text))
    # В разных версиях клиента create может возвращать либо bytes, либо объект с методом read().
    response = await client.audio.speech.create(
        model=settings.tts_model,
        voice=settings.default_voice,
        input=text,
        response_format="mp3",
    )

    # Если это уже bytes — используем как есть.
    if isinstance(response, (bytes, bytearray)):
        audio_bytes = bytes(response)
    # Если у объекта есть метод read() — пробуем прочитать из него байты (sync или async).
    elif hasattr(response, "read"):
        read_result = response.read()
        # read() может быть корутиной или синхронным методом.
        if hasattr(read_result, "__await__"):
            audio_bytes = await read_result  # type: ignore[assignment]
        else:
            audio_bytes = read_result  # type: ignore[assignment]
    else:
        # Фоллбек: пытаемся привести к bytes напрямую.
        audio_bytes = bytes(response)
    logger.info("TTS ответ получен, размер=%d байт", len(audio_bytes))
    return audio_bytes


async def generate_visual(summary_text: str) -> bytes:
    """
    Генерирует инфографическое изображение с помощью DALL‑E / Image Generation.
    Возвращает сырые байты изображения (PNG/JPEG), готовые для отправки в Telegram.
    """
    logger.info("Запрос генерации изображения по резюме, длина=%d", len(summary_text))
    prompt = IMAGE_PROMPT_TEMPLATE_RU.format(text=summary_text)
    response = await client.images.generate(
        model=settings.image_model,
        prompt=prompt,
        size="1024x1024",
        n=1,
    )
    data = response.data[0]

    # Путь 1: если есть base64 в ответе клиента
    b64 = getattr(data, "b64_json", None)
    if b64:
        image_bytes = base64.b64decode(b64)
        logger.info("Картинка получена из base64, размер=%d байт", len(image_bytes))
        return image_bytes

    # Путь 2: если есть URL — скачиваем картинку сами
    url = getattr(data, "url", None)
    if url:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        image_bytes = resp.content
        logger.info("Картинка скачана по URL, размер=%d байт", len(image_bytes))
        return image_bytes

    raise RuntimeError("Не удалось получить данные сгенерированного изображения.")


async def transcribe_audio(audio_bytes: bytes, mime_type: str | None = None) -> str:
    """
    Транскрибирует голосовое сообщение пользователя в текст.
    """
    buffer = BytesIO(audio_bytes)
    buffer.name = "audio.ogg"

    transcription = await client.audio.transcriptions.create(
        model=settings.stt_model,
        file=buffer,
        response_format="text",
        language="ru",
    )

    if isinstance(transcription, str):
        return transcription

    # Новые клиенты могут возвращать объект с атрибутом `.text`
    return getattr(transcription, "text", "")


