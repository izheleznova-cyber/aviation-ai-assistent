import asyncio
import logging

from telebot.types import Message

from openai_client import analyze_document, explain_image, generate_voice_answer
from utils.file_utils import download_file_as_bytes, format_analysis_report


logger = logging.getLogger(__name__)


def handle_photo(bot, message: Message) -> None:
    """
    Обработка фотографий и изображений.

    Логика:
    - если пользователь просит «объясни», «что на фото» и т.п. → общий анализ картинки;
    - иначе считаем, что это фото документа и запускаем документный анализ.
    """
    caption = (message.caption or "").lower()
    photo = message.photo[-1]
    file_bytes = download_file_as_bytes(bot, photo.file_id)

    # Пользователь хочет объяснение картинки, а не анализ документа
    if any(kw in caption for kw in ("объясни", "что на фото", "что изображено")):
        logger.info("Объяснение изображения по подписи: %r", (message.caption or "")[:200])
        explanation = asyncio.run(explain_image(file_bytes, user_question=message.caption))
        bot.send_message(message.chat.id, explanation)

        # Опционально — голосовое объяснение по итоговому тексту
        voice_bytes = asyncio.run(generate_voice_answer(explanation))
        bot.send_voice(message.chat.id, voice_bytes)
        return

    # По умолчанию — считаем, что это документ и делаем структурированный анализ
    logger.info("Запуск анализа фотографии как документа")
    analysis = asyncio.run(analyze_document(file_bytes))
    report_text = format_analysis_report(analysis)

    bot.send_message(message.chat.id, report_text)

    # Голосовое резюме (по краткому summary, если оно есть)
    summary = analysis.get("summary") or report_text
    voice_bytes = asyncio.run(generate_voice_answer(summary))
    bot.send_voice(message.chat.id, voice_bytes)


