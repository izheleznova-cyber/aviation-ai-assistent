from typing import Any, Dict


def download_file_as_bytes(bot, file_id: str) -> bytes:
    """
    Загружает файл Telegram по его file_id в память и возвращает сырые байты.
    Ожидается, что у объекта bot есть методы get_file и download_file (как в telebot).
    """
    file_info = bot.get_file(file_id)
    return bot.download_file(file_info.file_path)


def is_pdf(data: bytes) -> bool:
    """Простая проверка, выглядят ли данные как PDF-файл."""
    return data.startswith(b"%PDF")


def format_analysis_report(analysis: Dict[str, Any]) -> str:
    """
    Преобразует структурированный JSON анализа в читаемый текстовый отчёт.
    """
    summary = analysis.get("summary") or "Нет краткого резюме."
    key_points = analysis.get("key_points") or []
    risks = analysis.get("risks") or []
    recommendations = analysis.get("recommendations") or []

    lines: list[str] = []
    lines.append("📄 Итоговый отчёт по документу\n")
    lines.append("📝 Краткое резюме:")
    lines.append(summary)

    if key_points:
        lines.append("\n🔑 Ключевые пункты:")
        for idx, point in enumerate(key_points, start=1):
            lines.append(f"{idx}. {point}")

    if risks:
        lines.append("\n⚠️ Потенциальные риски:")
        for idx, risk in enumerate(risks, start=1):
            lines.append(f"{idx}. {risk}")

    if recommendations:
        lines.append("\n✅ Рекомендации:")
        for idx, rec in enumerate(recommendations, start=1):
            lines.append(f"{idx}. {rec}")

    return "\n".join(lines)


