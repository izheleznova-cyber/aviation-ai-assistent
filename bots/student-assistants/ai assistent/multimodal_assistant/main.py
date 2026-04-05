import logging

import telebot
from telebot.types import Message

from config import settings
from handlers.image_handler import handle_photo
from handlers.pdf_handler import handle_pdf
from handlers.text_handler import handle_text
from handlers.voice_handler import handle_voice


if not settings.telegram_token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in environment variables.")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(settings.telegram_token, parse_mode="HTML")


@bot.message_handler(commands=["start"])
def handle_start(message: Message) -> None:
    """Приветственное сообщение и краткая справка по возможностям ассистента."""
    logger.info("Получена команда /start от user_id=%s", getattr(message.from_user, "id", None))
    text = (
        "👋 Привет! Я мультимодальный ассистент.\n\n"
        "Я умею анализировать:\n"
        "- PDF-документы,\n"
        "- фото документов и любые изображения,\n"
        "- текстовые сообщения,\n"
        "- голосовые сообщения.\n\n"
        "Попробуй отправить мне файл или просто задай вопрос.\n"
        "Подсказки:\n"
        "- Напиши «объясни ...» — и я отвечу голосом + текстом.\n"
        "- Напиши «покажи ...» — и я сгенерирую инфографику."
    )
    bot.send_message(message.chat.id, text)


@bot.message_handler(content_types=["text"])
def on_text(message: Message) -> None:
    """Маршрутизация текстовых сообщений в текстовый обработчик."""
    if message.text and message.text.startswith("/"):
        return
    logger.info(
        "Текстовое сообщение от user_id=%s: %r",
        getattr(message.from_user, "id", None),
        (message.text or "")[:200],
    )
    handle_text(bot, message)


@bot.message_handler(content_types=["photo"])
def on_photo(message: Message) -> None:
    """Маршрутизация фотографий/изображений в обработчик документов по фото."""
    logger.info(
        "Фото от user_id=%s, caption=%r",
        getattr(message.from_user, "id", None),
        (message.caption or "")[:200],
    )
    handle_photo(bot, message)


@bot.message_handler(content_types=["document"])
def on_document(message: Message) -> None:
    """Маршрутизация документов (в первую очередь PDF) в соответствующий обработчик."""
    logger.info(
        "Документ от user_id=%s, mime_type=%s, file_name=%r",
        getattr(message.from_user, "id", None),
        getattr(message.document, "mime_type", None),
        getattr(message.document, "file_name", None),
    )
    handle_pdf(bot, message)


@bot.message_handler(content_types=["voice"])
def on_voice(message: Message) -> None:
    """Маршрутизация голосовых сообщений в голосовой обработчик."""
    logger.info(
        "Голосовое сообщение от user_id=%s, duration=%s",
        getattr(message.from_user, "id", None),
        getattr(message.voice, "duration", None),
    )
    handle_voice(bot, message)


if __name__ == "__main__":
    logger.info("Запуск мультимодального ассистента")
    bot.infinity_polling()


