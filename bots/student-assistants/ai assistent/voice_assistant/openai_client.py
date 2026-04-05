import logging
from io import BytesIO

from openai import AsyncOpenAI

from config import settings


logger = logging.getLogger(__name__)


def _build_client() -> AsyncOpenAI:
    if settings.openai_api_base:
        return AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_api_base)
    return AsyncOpenAI(api_key=settings.openai_api_key)


client = _build_client()


async def transcribe_audio(audio_bytes: bytes) -> str:
    """Распознаёт русскую речь из голосового сообщения."""
    logger.info("Запрос STT: размер аудио=%d байт", len(audio_bytes))
    buffer = BytesIO(audio_bytes)
    buffer.name = "audio.ogg"

    transcription = await client.audio.transcriptions.create(
        model=settings.stt_model,
        file=buffer,
        response_format="text",
        language="ru",
    )

    if isinstance(transcription, str):
        logger.info("Ответ STT (строка), длина=%d", len(transcription))
        return transcription

    text = getattr(transcription, "text", "")
    logger.info("Ответ STT (объект), длина=%d", len(text))
    return text


async def chat_answer(user_text: str) -> str:
    """Генерирует ответ ассистента на основе текста пользователя."""
    logger.info("Запрос к голосовому GPT, длина текста=%d", len(user_text))
    completion = await client.chat.completions.create(
        model=settings.gpt_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты голосовой ассистент в Telegram. Отвечай кратко и по делу, "
                    "на понятном русском языке. Избегай слишком длинных монологов."
                ),
            },
            {"role": "user", "content": user_text},
        ],
        temperature=0.6,
    )
    text = completion.choices[0].message.content or ""
    logger.info("Ответ голосового GPT получен, длина=%d", len(text))
    return text


async def generate_voice_answer(text: str) -> bytes:
    """Генерирует голосовой ответ (MP3) по тексту."""
    logger.info("Запрос TTS (voice_assistant), длина текста=%d", len(text))
    response = await client.audio.speech.create(
        model=settings.tts_model,
        voice=settings.default_voice,
        input=text,
        response_format="mp3",
    )

    if isinstance(response, (bytes, bytearray)):
        audio_bytes = bytes(response)
    elif hasattr(response, "read"):
        read_result = response.read()
        if hasattr(read_result, "__await__"):
            audio_bytes = await read_result  # type: ignore[assignment]
        else:
            audio_bytes = read_result  # type: ignore[assignment]
    else:
        audio_bytes = bytes(response)
    logger.info("Ответ TTS (voice_assistant), размер=%d байт", len(audio_bytes))
    return audio_bytes


