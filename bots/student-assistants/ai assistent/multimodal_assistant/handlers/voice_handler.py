import asyncio
import logging

from telebot.types import Message

from openai_client import chat_answer, generate_voice_answer, transcribe_audio
from utils.file_utils import download_file_as_bytes


logger = logging.getLogger(__name__)


def handle_voice(bot, message: Message) -> None:
    """
    Обработка голосовых сообщений:
    - STT (распознаём речь),
    - анализ через GPT,
    - возвращаем голосовой ответ + текст.
    """
    voice = message.voice
    if voice is None:
        return

    logger.info("Начало обработки голосового сообщения, duration=%s", getattr(voice, "duration", None))
    file_bytes = download_file_as_bytes(bot, voice.file_id)
    transcription = asyncio.run(transcribe_audio(file_bytes, mime_type="audio/ogg"))

    if not transcription:
        logger.warning("Не удалось распознать голосовое сообщение")
        bot.send_message(message.chat.id, "Не удалось распознать голосовое сообщение.")
        return

    logger.info("Успешная транскрибация, длина текста=%d", len(transcription))
    answer_text = asyncio.run(chat_answer(transcription))
    voice_bytes = asyncio.run(generate_voice_answer(answer_text))

    bot.send_message(message.chat.id, f"🗣 Распознанный текст:\n{transcription}")
    bot.send_voice(message.chat.id, voice_bytes, caption="Вот голосовой ответ на ваше сообщение.")


