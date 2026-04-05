import asyncio
import logging

from telebot.types import Message

from openai_client import chat_answer, generate_visual, generate_voice_answer


logger = logging.getLogger(__name__)


def handle_text(bot, message: Message) -> None:
    """
    Обработка обычных текстовых сообщений.

    Логика выбора формата ответа:
    - если в тексте есть «покажи» — генерируем изображение (DALL‑E) + текст;
    - если в тексте есть «объясни» — генерируем голос + текст;
    - иначе — только текстовый ответ.
    """
    user_text = (message.text or "").strip()
    lower_text = user_text.lower()

    # Визуальный запрос
    if "покажи" in lower_text or "схему" in lower_text or "картинку" in lower_text:
        logger.info("Обработка визуального запроса: %r", user_text[:200])
        answer_text = asyncio.run(chat_answer(user_text))
        image_bytes = asyncio.run(generate_visual(answer_text))

        bot.send_message(message.chat.id, answer_text)
        bot.send_photo(
            message.chat.id,
            image_bytes,
            caption="🖼 Визуальная инфографика по вашему запросу.",
        )
        return

    # Голосовое объяснение
    if "объясни" in lower_text or "расскажи" in lower_text:
        logger.info("Обработка голосового запроса: %r", user_text[:200])
        answer_text = asyncio.run(chat_answer(user_text))
        voice_bytes = asyncio.run(generate_voice_answer(answer_text))

        bot.send_message(message.chat.id, answer_text)
        bot.send_voice(message.chat.id, voice_bytes)
        return

    # Только текст
    logger.info("Обработка текстового запроса: %r", user_text[:200])
    answer_text = asyncio.run(chat_answer(user_text))
    bot.send_message(message.chat.id, answer_text)


