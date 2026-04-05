import asyncio
import logging
import time
import telebot
from telebot.types import Message
from PIL import Image
import io

from config import PHYSICS_CHECKER_PROMPT
from qwen_client import check_lab_report

# ========== НАСТРОЙКИ ==========

TELEGRAM_BOT_TOKEN = "8673333475:AAFtjex93g22f4JJz7QqCvU1LSEmzsPMX2U"  # Замени на свой!
ALLOWED_USERS = {2042999729, 7338249703}  # Твой ID + ID студентов
ADMIN_IDS = [2042999729]

# Глобальный словарь для хранения фото пользователей
user_lab_photos = {}  # {user_id: {'photos': [], 'page_count': 0}}

# ========== ЛОГИРОВАНИЕ ==========

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# ========== БОТ ==========

bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN, parse_mode=None)

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def compress_image(image_bytes: bytes, max_size: tuple = (1024, 1024)) -> bytes:
    """Сжимает изображение для отправки в Qwen."""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        
        if image.mode in ('RGBA', 'P'):
            image = image.convert('RGB')
        
        # Уменьшаем размер (было 1280, ставим 1024)
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
        
        output = io.BytesIO()
        # Снижаем качество до 75 (было 85)
        image.save(output, format='JPEG', quality=75, optimize=True)
        
        compressed_size = len(output.getvalue())
        original_size = len(image_bytes)
        
        logger.info(f"📦 Сжатие: {original_size} → {compressed_size} байт")
        
        return output.getvalue()
    except Exception as e:
        logger.error(f"❌ Ошибка сжатия: {e}")
        return image_bytes


def send_long_message(bot, chat_id, text: str, chunk_size: int = 2000):  # Было 3000
    """Отправляет длинное сообщение частями (безопасный размер)."""
    if len(text) <= chunk_size:
        bot.send_message(chat_id, text, parse_mode=None)
        return
    
    chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
    
    for i, chunk in enumerate(chunks, 1):
        prefix = f"(часть {i}/{len(chunks)})\n" if len(chunks) > 1 else ""
        bot.send_message(chat_id, prefix + chunk, parse_mode=None)
        time.sleep(0.5)

# ========== ОБРАБОТЧИКИ КОМАНД (ДОЛЖНЫ БЫТЬ ПЕРВЫМИ!) ==========

@bot.message_handler(commands=["start"])
def handle_start(message: Message):
    """Приветствие + инструкция."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Доступ только для студентов группы.", parse_mode=None)
        return
    
    bot.send_message(
        chat_id,
        "👋 Привет! Я — нейро-помощник преподавателя 🤖\n\n"
        "Я помогу проверить твой отчёт по лабораторной работе по физике.\n\n"
        "📋 Что я проверяю:\n"
        "• Название и цель работы\n"
        "• Схему установки и оборудование\n"
        "• Теорию и формулы\n"
        "• Таблицы измерений и расчёты\n"
        "• Погрешности и графики\n"
        "• Вывод (по цели работы)\n"
        "• Технический английский ✈️🇧\n\n"
        "📸 Как отправить работу:\n"
        "1. Отправляй фото страниц по одной с правильной ориентацией))\n"
        "2. Я буду подтверждать каждую страницу\n"
        "3. Когда всё готово — напиши /check\n"
        "4. Я проанализирую ВСЕ страницы и дам отчёт!\n\n"
        "⚡ Команды:\n"
        "/check — начать проверку загруженных страниц\n"
        "/status — показать список страниц\n"
        "/del N — удалить страницу N (пример: /del 2)\n"
        "/cancel — отменить всю загрузку\n"
        "/help — справка",
        parse_mode=None
    )

@bot.message_handler(commands=["check"])
def handle_check_command(message: Message):
    """Начинает проверку ВСЕХ загруженных фото как единого отчёта."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    if user.id not in user_lab_photos or not user_lab_photos[user.id]['photos']:
        bot.send_message(chat_id, "❌ Нет загруженных фото.\nОтправь сначала страницы лабораторной.", parse_mode=None)
        return
    
    photos = user_lab_photos[user.id]['photos']
    page_count = len(photos)
    
    logger.info(f"🔬 Начинаю проверку отчёта из {page_count} страниц от user_id={user.id}")
    
    bot.send_message(
        chat_id,
        f"🔬 Анализирую отчёт ({page_count} страниц)...\n⏳ Это займёт 45-90 секунд...",
        parse_mode=None
    )
    
    try:
        # ОТПРАВЛЯЕМ ВСЕ ФОТО В ОДНОМ ЗАПРОСЕ!
        result = asyncio.run(check_lab_report(photos, PHYSICS_CHECKER_PROMPT))
        
        if result['success']:
            # Формируем красивый отчёт
            report_text = f"📊 <b>РЕЗУЛЬТАТ ПРОВЕРКИ:</b>\n\n{result['text']}"
            send_long_message(bot, chat_id, report_text)
            logger.info(f"✅ Отчёт отправлен для user_id={user.id}")
        else:
            bot.send_message(chat_id, f"❌ Ошибка анализа: {result['text']}", parse_mode=None)
            
    except Exception as e:
        logger.error(f"❌ Ошибка проверки: {e}")
        import traceback
        logger.error(traceback.format_exc())
        bot.send_message(chat_id, f"😕 Ошибка: {e}", parse_mode=None)
    
    finally:
        # Очищаем коллекцию после проверки
        user_lab_photos[user.id] = {'photos': [], 'page_count': 0}

@bot.message_handler(commands=["status"])
def handle_status_command(message: Message):
    """Показывает статус загрузки с номерами страниц."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    if user.id in user_lab_photos and user_lab_photos[user.id]['photos']:
        count = len(user_lab_photos[user.id]['photos'])
        
        # Формируем список страниц
        pages_list = "\n".join([f"{i}. 📄 Страница {i}" for i in range(1, count + 1)])
        
        bot.send_message(
            chat_id,
            f"📊 <b>Загруженные страницы:</b>\n\n"
            f"{pages_list}\n\n"
            f"🗑️ Удалить страницу: /del номер\n"
            f"✅ Проверить отчёт: /check\n"
            f"❌ Отменить всё: /cancel",
            parse_mode="HTML"
        )
    else:
        bot.send_message(chat_id, "📭 Нет загруженных фото. Отправь лабораторную работу.", parse_mode=None)


@bot.message_handler(commands=["cancel"])
def handle_cancel_command(message: Message):
    """Отменяет загрузку."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    if user.id in user_lab_photos and user_lab_photos[user.id]['photos']:
        count = len(user_lab_photos[user.id]['photos'])
        user_lab_photos[user.id] = {'photos': [], 'page_count': 0}
        
        bot.send_message(
            chat_id,
            f"❌ Загрузка отменена.\n"
            f"Удалено {count} страниц.\n\n"
            f"Отправь фото заново, если нужно.",
            parse_mode=None
        )
    else:
        bot.send_message(chat_id, "✅ Нечего отменять. Загрузи фото сначала.", parse_mode=None)

@bot.message_handler(commands=["del", "remove"])
def handle_delete_page(message: Message):
    """Удаляет конкретную страницу из загруженных: /del 2"""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    # Парсим номер страницы из команды
    try:
        parts = message.text.split()
        if len(parts) < 2:
            bot.send_message(
                chat_id,
                "❌ Укажи номер страницы.\nПример: /del 2",
                parse_mode=None
            )
            return
        
        page_num = int(parts[1])
    except ValueError:
        bot.send_message(chat_id, "❌ Номер страницы должен быть числом.", parse_mode=None)
        return
    
    # Проверяем, есть ли фото у пользователя
    if user.id not in user_lab_photos or not user_lab_photos[user.id]['photos']:
        bot.send_message(chat_id, "📭 Нет загруженных фото.", parse_mode=None)
        return
    
    photos = user_lab_photos[user.id]['photos']
    total = len(photos)
    
    if page_num < 1 or page_num > total:
        bot.send_message(
            chat_id,
            f"❌ Страница {page_num} не найдена.\n"
            f"Доступно страниц: 1–{total}",
            parse_mode=None
        )
        return
    
    # Удаляем страницу (индекс = номер - 1)
    deleted = user_lab_photos[user.id]['photos'].pop(page_num - 1)
    
    bot.send_message(
        chat_id,
        f"✅ Страница {page_num} удалена.\n"
        f"📄 Осталось страниц: {len(user_lab_photos[user.id]['photos'])}\n\n"
        f"• Отправь новую страницу 📸\n"
        f"• Или напиши /check для проверки",
        parse_mode=None
    )
    
    logger.info(f"🗑️ User {user.id} deleted page {page_num}")




@bot.message_handler(commands=["help"])
def handle_help_command(message: Message):
    """Справка."""
    bot.send_message(
        message.chat.id,
        "📖 Справка по боту:\n\n"
        "📸 Отправляй фото страниц лабораторной по одной.\n"
        "✅ Я подтвержу каждую страницу.\n"
        "🔍 Когда всё готово — напиши /check.\n"
        "📊 Я проверю ВСЕ страницы и дам отчёт.\n\n"
        "⚡ Команды:\n"
        "/start — приветствие и инструкция\n"
        "/check — начать проверку\n"
        "/status — проверить статус загрузки\n"
        "/cancel — отменить загрузку",
        parse_mode=None
    )

# ========== ОБРАБОТЧИКИ ФОТО (ПОСЛЕ КОМАНД!) ==========

@bot.message_handler(content_types=["photo"])
def handle_lab_photo(message: Message):
    """Принимает фото и спрашивает про следующие страницы."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Доступ только для студентов группы.", parse_mode=None)
        return
    
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        file_data = bot.download_file(file_info.file_path)
        compressed_data = compress_image(file_data, max_size=(1280, 1280))
        
        if user.id not in user_lab_photos:
            user_lab_photos[user.id] = {'photos': [], 'page_count': 0}
        
        user_lab_photos[user.id]['photos'].append(compressed_data)
        user_lab_photos[user.id]['page_count'] += 1
        
        page_num = user_lab_photos[user.id]['page_count']
        
        bot.send_message(
            chat_id,
            f"✅ Страница {page_num} сохранена 📄\n\n"
            f"🤔 Есть ещё страницы?\n"
            f"• Отправь следующее фото 📸\n"
            f"• Или напиши /check — начать проверку ✅\n"
            f"• Или /cancel — отменить ❌",
            parse_mode=None
        )
        
    except Exception as e:
        logger.error(f"❌ Ошибка загрузки фото: {e}")
        bot.send_message(chat_id, f"😕 Ошибка: {e}\nПопробуй ещё раз!", parse_mode=None)

# ========== ОБРАБОТЧИКИ ТЕКСТА (В КОНЦЕ!) ==========

@bot.message_handler(content_types=["text"])
def handle_text(message: Message):
    """Обработка текстовых сообщений (если это не команда)."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    bot.send_message(
        chat_id,
        "🤔 Я понимаю только:\n"
        "• Фото страниц лабораторной 📸\n"
        "• Команды: /start, /check, /status, /cancel, /help\n\n"
        "Отправь фото или используй команду!",
        parse_mode=None
    )

# ========== ЗАПУСК ==========

if __name__ == "__main__":
    logger.info("🚀 Physics Bot запущен!")
    bot.infinity_polling()