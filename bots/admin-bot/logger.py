# logger.py — Исправленная и рабочая версия
import logging
import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Any

# =============================================================================
# КОНСТАНТЫ (можно переопределить в .env или config.py)
# =============================================================================
LOG_FILE = os.getenv('LOG_FILE', 'logs/bot.log')
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')


# =============================================================================
# НАСТРОЙКА ЛОГГЕРА
# =============================================================================
def setup_logger(name: str = 'academic_bot', 
                 log_file: str = LOG_FILE, 
                 level: str = LOG_LEVEL) -> logging.Logger:
    """Настройка и возврат настроенного логгера"""
    
    # Создаём папку для логов
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
    
    # Создаём логгер
    logger_instance = logging.getLogger(name)
    logger_instance.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Если хендлеры уже есть — не добавляем повторно (защита от дублей)
    if logger_instance.handlers:
        return logger_instance
    
    # Формат сообщений
    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Файловый обработчик
    file_handler = logging.FileHandler(log_file, encoding='utf-8', mode='a')
    file_handler.setFormatter(formatter)
    file_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger_instance.addHandler(file_handler)
    
    # Консольный обработчик
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger_instance.addHandler(console_handler)
    
    return logger_instance


# Глобальный логгер (инициализируется один раз)
logger = setup_logger()


# =============================================================================
# ФУНКЦИИ ЛОГИРОВАНИЯ
# =============================================================================

def log_user_interaction(
    user_id: int,
    username: str,
    input_type: str,
    question: str,
    result: str,
    language: str = 'ru',
    metadata: Optional[Dict[str, Any]] = None
) -> None:
    """Логирование взаимодействия пользователя с ботом"""
    if metadata is None:
        metadata = {}
    
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'user_id': user_id,
        'username': username,
        'input_type': input_type,
        'question': question,
        'result': result,
        'language': language,
        'metadata': metadata
    }
    
    logger.info(json.dumps(log_entry, ensure_ascii=False))


def log_error(error_type: str, error_message: str, context: Optional[Dict[str, Any]] = None) -> None:
    """Логирование ошибок"""
    context_str = f" | context:{json.dumps(context, ensure_ascii=False)}" if context else ""
    logger.error(f"ERROR | type:{error_type} | message:{error_message}{context_str}")


def log_dialogue_event(
    user_id: int, 
    username: str, 
    event_type: str, 
    question: str, 
    answer: str, 
    metadata: Optional[Dict[str, Any]] = None
) -> None:
    """Структурированное логирование диалога"""
    if metadata is None:
        metadata = {}
    
    log_entry = {
        'event': event_type,
        'user_id': user_id,
        'username': username,
        'question_preview': question[:100] if question else None,
        'answer_preview': answer[:100] if answer else None,
        'timestamp': datetime.now().isoformat(),
        **metadata
    }
    
    # JSON-лог для парсинга внешними системами
    logger.info(f"DIALOGUE_EVENT: {json.dumps(log_entry, ensure_ascii=False)}")
    
    # Человекочитаемый лог для отладки
    logger.debug(f"💬 [{username}] {question[:50]}... → {answer[:50]}...")