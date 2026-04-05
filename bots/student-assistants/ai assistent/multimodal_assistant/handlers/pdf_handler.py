import asyncio
import logging

from telebot.types import Message

from openai_client import analyze_document, generate_voice_answer
from utils.file_utils import download_file_as_bytes, format_analysis_report


logger = logging.getLogger(__name__)


def handle_pdf(bot, message: Message) -> None:
    """
    Обработка PDF-документов:
    - анализ содержимого,
    - текстовый отчёт + голосовой файл.
    """
    document = message.document
    if document is None:
        return

    if document.mime_type != "application/pdf":
        bot.send_message(message.chat.id, "Пока что я обрабатываю только PDF-документы.")
        return

    logger.info(
        "Запуск анализа PDF: file_name=%r, mime_type=%s",
        getattr(document, "file_name", None),
        document.mime_type,
    )
    file_bytes = download_file_as_bytes(bot, document.file_id)
    analysis = asyncio.run(analyze_document(file_bytes))
    report_text = format_analysis_report(analysis)

    bot.send_message(message.chat.id, report_text)

    summary = analysis.get("summary") or report_text
    voice_bytes = asyncio.run(generate_voice_answer(summary))
    bot.send_voice(message.chat.id, voice_bytes)


