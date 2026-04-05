import asyncio
import logging

import telebot
from telebot.types import Message

from config import settings
from openai_client import chat_answer, generate_voice_answer, transcribe_audio


if not settings.telegram_token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN_VOICE is not set.")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(settings.telegram_token, parse_mode="HTML")


@bot.message_handler(commands=["start"])
def handle_start(message: Message) -> None:
    """Приветственное сообщение для голосового ассистента."""
    logger.info("voice_assistant: /start от user_id=%s", getattr(message.from_user, "id", None))
    bot.send_message(
        message.chat.id,
        "👋 Привет! Я голосовой ассистент.\n\n"
        "Отправь мне голосовое сообщение — я распознаю текст и отвечу тебе голосом.",
    )


@bot.message_handler(content_types=["voice"])
def handle_voice_message(message: Message) -> None:
    """Обработка голосовых сообщений: распознавание и ответ голосом."""
    voice = message.voice
    if voice is None:
        return

    logger.info(
        "voice_assistant: получено голосовое сообщение от user_id=%s, duration=%s",
        getattr(message.from_user, "id", None),
        getattr(voice, "duration", None),
    )

    file_info = bot.get_file(voice.file_id)
    audio_bytes = bot.download_file(file_info.file_path)

    text = asyncio.run(transcribe_audio(audio_bytes))
    if not text:
        logger.warning("voice_assistant: не удалось распознать голосовое сообщение")
        bot.send_message(message.chat.id, "Не удалось распознать голосовое сообщение.")
        return

    answer_text = asyncio.run(chat_answer(text))
    voice_bytes = asyncio.run(generate_voice_answer(answer_text))

    bot.send_message(message.chat.id, f"🗣 Распознанный текст:\n{text}")
    bot.send_voice(message.chat.id, voice_bytes, caption="Вот мой голосовой ответ.")


if __name__ == "__main__":
    logger.info("voice_assistant: бот запущен")
    bot.infinity_polling()


