import asyncio
import logging

import telebot
from telebot import types
from telebot.types import Message

from config import settings
from openai_client import STYLE_PRESETS, generate_image


if not settings.telegram_token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN_IMAGE is not set.")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(settings.telegram_token, parse_mode="HTML")


# Человекочитаемые названия стилей для кнопок.
STYLE_LABELS: dict[str, str] = {
    "realistic": "📸 Реалистичный",
    "3d": "🧊 3D-рендер",
    "flat": "🧩 Минималистичный",
    "sketch": "✏️ Скетч",
    "cartoon": "🎨 Мультяшный",
}

# Текущий стиль для каждого чата.
user_styles: dict[int, str] = {}


def get_user_style(chat_id: int) -> str:
    """Возвращает текущий стиль пользователя или стиль по умолчанию."""
    return user_styles.get(chat_id, "realistic")


def build_style_keyboard() -> types.ReplyKeyboardMarkup:
    """Создаёт клавиатуру с выбором стиля изображения."""
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    buttons = [types.KeyboardButton(label) for label in STYLE_LABELS.values()]
    kb.add(*buttons)
    return kb


@bot.message_handler(commands=["start"])
def handle_start(message: Message) -> None:
    """Приветственное сообщение для бота‑генератора изображений."""
    logger.info("image_generator: /start от user_id=%s", getattr(message.from_user, "id", None))
    text = (
        "🎨 Привет! Я генератор изображений.\n\n"
        "1️⃣ Выбери стиль через команду /style (или кнопки ниже).\n"
        "2️⃣ Отправь текст, что должно быть на картинке (объект или сцена).\n\n"
        "По умолчанию используется реалистичный стиль."
    )
    bot.send_message(message.chat.id, text, reply_markup=build_style_keyboard())


@bot.message_handler(commands=["style"])
def handle_style_command(message: Message) -> None:
    """Команда для выбора стиля генерации изображений."""
    logger.info("image_generator: /style от user_id=%s", getattr(message.from_user, "id", None))
    bot.send_message(
        message.chat.id,
        "Выбери стиль генерации изображения:",
        reply_markup=build_style_keyboard(),
    )


@bot.message_handler(content_types=["text"])
def handle_prompt(message: Message) -> None:
    """
    Обработка текстовых описаний для генерации изображений и выбор стиля.

    - Если текст совпадает с одним из названий стиля — обновляем стиль.
    - Иначе считаем текст описанием объекта и генерируем картинку в текущем стиле.
    """
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return

    chat_id = message.chat.id

    # Проверяем, не выбрал ли пользователь стиль
    for key, label in STYLE_LABELS.items():
        if text == label:
            user_styles[chat_id] = key
            logger.info("image_generator: выбран стиль %s для chat_id=%s", key, chat_id)
            bot.send_message(chat_id, f"Стиль по умолчанию установлен: {label}")
            return

    # Иначе — это запрос на генерацию изображения
    style_key = get_user_style(chat_id)
    logger.info(
        "image_generator: генерация от user_id=%s, стиль=%s, объект=%r",
        getattr(message.from_user, "id", None),
        style_key,
        text[:200],
    )
    bot.send_message(chat_id, "Генерирую изображение, подожди пару секунд…")
    image_bytes = asyncio.run(generate_image(text, style_key))
    bot.send_photo(chat_id, image_bytes, caption=f"Стиль: {STYLE_LABELS.get(style_key, style_key)}")


if __name__ == "__main__":
    logger.info("image_generator: бот запущен")
    bot.infinity_polling()


