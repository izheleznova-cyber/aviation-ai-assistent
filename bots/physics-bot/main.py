#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Physics Lab Bot — Универсальный бот для проверки лабораторных работ
"""
# ========== НАСТРОЙКИ ==========
MAX_PHOTOS_PER_CHECK = 5  # Максимум фото за одну проверку

import logging
import sys
import os
import re
import io
import time
from PIL import Image, ExifTags
import telebot
from telebot.types import Message
from dotenv import load_dotenv

load_dotenv()

# ========== ИМПОРТЫ ==========
from config import PHYSICS_CHECKER_PROMPT
from qwen_client import check_lab_report
from database import register_student, get_student_info, save_report, init_database
from validator import LabWorkValidator

# ========== НАСТРОЙКА ЛОГИРОВАНИЯ (МИНИМАЛЬНАЯ) ==========
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8', mode='a', delay=True),
        logging.StreamHandler(sys.stdout)
    ],
    force=True
)

logger = logging.getLogger(__name__)

# 🔇 Отключаем шумные библиотеки
logging.getLogger('telebot').setLevel(logging.CRITICAL)
logging.getLogger('telebot.apihelper').setLevel(logging.CRITICAL)
logging.getLogger('urllib3').setLevel(logging.CRITICAL)
logging.getLogger('openai').setLevel(logging.CRITICAL)
logging.getLogger('requests').setLevel(logging.CRITICAL)

# Фильтр: обрезаем большие сообщения
class LogTruncator(logging.Filter):
    MAX_LEN = 500
    def filter(self, record):
        msg = record.getMessage()
        if len(msg) > self.MAX_LEN:
            record.msg = msg[:self.MAX_LEN] + f"... (ещё {len(msg)-self.MAX_LEN} симв.)"
        if record.levelno >= logging.ERROR:
            record.exc_info = None
        return True

logger.addFilter(LogTruncator())

# ========== НАСТРОЙКИ ==========
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    logger.error("❌ TELEGRAM_BOT_TOKEN не найден!"); sys.exit(1)

ALLOWED_USERS = {
    2042999729, 7338249703, 1483780156, 1462845930, 920966316,
    1389763581, 8426766036, 964012431, 1298502157, 7487177880,
    1082676696, 808656834, 1844741628, 1660394980, 5347365392,
    1361196427, 912861345, 933696918, 900445208, 999559966,
    5604574589, 1360330159, 873603479, 7117944668, 6499359257,
    6629404874, 1021918603, 1234879888, 860908290, 2013763777,
    1049102377, 1211679017, 772211979, 6608203353, 6136341274,
    909812556, 925326704, 1250965630, 6232738230, 1241667689,
    1105239390, 1168507974, 912193104, 690151591, 6901515191,
    1250965630, 6232738230, 1241667689, 1105239390, 1168507974,
    912193104, 690151591, 6901515191, 105239390, 1168507974,
    912193104, 690151591, 6901515191,1179969890,1051962248, 
    930353174, 512513798
}
ADMIN_IDS = [2042999729]

user_sessions = {}
validator = LabWorkValidator()
bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN, parse_mode=None)

# Инициализация БД
init_database()
logger.info("🚀 Physics Bot запущен")

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def compress_and_rotate(image_bytes: bytes, max_size=(1024, 1024)) -> bytes:
    """Сжимает и поворачивает фото"""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        try:
            for o in ExifTags.TAGS:
                if ExifTags.TAGS[o] == 'Orientation':
                    break
            exif = image._getexif()
            if exif:
                val = exif.get(o)
                if val == 3: image = image.rotate(180, expand=True)
                elif val == 6: image = image.rotate(270, expand=True)
                elif val == 8: image = image.rotate(90, expand=True)
        except: pass
        if image.mode in ('RGBA', 'P'): image = image.convert('RGB')
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, format='JPEG', quality=75, optimize=True)
        return out.getvalue()
    except Exception as e:
        logger.error(f"❌ Ошибка фото: {str(e)[:100]}")
        return image_bytes

def send_long_message(bot, chat_id, text: str, chunk_size: int = 1500):
    """Отправляет длинное сообщение частями"""
    if not text or len(text) <= chunk_size:
        bot.send_message(chat_id, text or "", parse_mode=None)
        return
    chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
    for i, chunk in enumerate(chunks, 1):
        prefix = f"({i}/{len(chunks)}) " if len(chunks) > 1 else ""
        try:
            bot.send_message(chat_id, prefix + chunk, parse_mode=None)
            time.sleep(0.3)
        except Exception as e:
            logger.error(f"❌ Ошибка отправки: {str(e)[:100]}")
            break

def format_detailed_report(parsed: dict) -> str:
    """Формирует ОЧЕНЬ подробный отчёт"""
    
    # Заголовок
    report = f"📋 <b>{parsed.get('title', 'Лабораторная работа')}</b>\n\n"
    report += f"🏆 <b>ОБЩАЯ ОЦЕНКА: {parsed['overall_score']}/100</b> ({parsed['status']})\n\n"
    
    # 🔥 ДЕТАЛЬНАЯ РАСШИФРОВКА
    report += f"<b>📊 ПОДРОБНАЯ РАСШИФРОВКА:</b>\n"
    report += f"<code>{'='*45}</code>\n\n"
    
    # Сильные и слабые стороны
    strong_points = []
    weak_points = []
    medium_points = []
    
    for crit_name, crit_data in parsed.get('scores', {}).items():
        score = crit_data.get('score', 0)
        max_score = crit_data.get('max', 5)
        pct = (score / max_score * 100) if max_score > 0 else 0
        
        crit_display = crit_name.replace('_', ' ').title()
        
        if pct >= 100:
            strong_points.append(f"✅ {crit_display}: {score}/{max_score} (100%)")
        elif pct >= 70:
            medium_points.append(f"🟡 {crit_display}: {score}/{max_score} ({pct:.0f}%)")
        else:
            weak_points.append(f"❌ {crit_display}: {score}/{max_score} ({pct:.0f}%)")
    
    # Вывод по категориям
    if strong_points:
        report += f"<b>✅ ОТЛИЧНО ({len(strong_points)} критериев):</b>\n"
        for point in strong_points[:10]:
            report += f"{point}\n"
        report += "\n"
    
    if medium_points:
        report += f"<b>🟡 ХОРОШО, НО МОЖНО ЛУЧШЕ ({len(medium_points)}):</b>\n"
        for point in medium_points[:10]:
            report += f"{point}\n"
        report += "\n"
    
    if weak_points:
        report += f"<b>❌ ТРЕБУЕТ УЛУЧШЕНИЯ ({len(weak_points)}):</b>\n"
        for point in weak_points[:10]:
            report += f"{point}\n"
        report += "\n"
    
    report += f"<code>{'='*45}</code>\n\n"
    
    # 🔥 РЕКОМЕНДАЦИИ ПО АНГЛИЙСКИМ ТЕРМИНАМ
    report += f"<b>🇬🇧 РЕКОМЕНДУЕМЫЕ АНГЛИЙСКИЕ ТЕРМИНЫ:</b>\n"
    
    title_lower = parsed.get('title', '').lower()
    
    if 'капилляр' in title_lower or 'capillary' in title_lower:
        report += f"• <b>Surface tension</b> (поверхностное натяжение)\n"
        report += f"• <b>Contact angle</b> (краевой угол)\n"
        report += f"• <b>Capillary rise</b> (капиллярный подъём)\n"
        report += f"• <b>Pore diameter</b> (диаметр пор)\n"
    elif 'магнитн' in title_lower or 'magnetic' in title_lower:
        report += f"• <b>Magnetic field</b> (магнитное поле)\n"
        report += f"• <b>Deflection angle</b> (угол отклонения)\n"
        report += f"• <b>Horizontal component</b> (горизонтальная составляющая)\n"
        report += f"• <b>Tangent galvanometer</b> (тангенс-гальванометр)\n"
    else:
        report += f"• <b>Measurement uncertainty</b> (погрешность)\n"
        report += f"• <b>Confidence interval</b> (доверительный интервал)\n"
        report += f"• <b>Student's t-coefficient</b> (коэффициент Стьюдента)\n"
    
    report += f"\n"
    
    # 🔥 ПОДРОБНЫЕ КОММЕНТАРИИ
    if parsed.get('strong'):
        report += f"<b>💪 СИЛЬНЫЕ СТОРОНЫ РАБОТЫ:</b>\n"
        for item in parsed['strong'][:5]:
            item = complete_sentence(item)
            report += f"• {item}\n"
        report += f"\n"
    
    if parsed.get('weak'):
        report += f"<b>🔧 КОНКРЕТНЫЕ РЕКОМЕНДАЦИИ:</b>\n"
        for item in parsed['weak'][:5]:
            item = complete_sentence(item)
            report += f"• {item}\n"
        report += f"\n"
    
    # Итог
    if parsed.get('summary'):
        summary = complete_sentence(parsed['summary'], max_len=200)
        report += f"<b>🎯 ОБЩИЙ ВЫВОД:</b> {summary}\n"
    
    return report







def complete_sentence(text: str, max_len: int = 150) -> str:
    """Завершает предложение корректно (не обрывает на полуслове)"""
    if not text or len(text) <= max_len:
        return text
    
    # Обрезаем до max_len
    truncated = text[:max_len]
    
    # Ищем последнюю точку, запятую, или пробел
    for punct in ['.', ',', ';', ':', ' ']:
        last_pos = truncated.rfind(punct)
        if last_pos > max_len // 2:  # Не раньше середины
            return truncated[:last_pos + 1].strip()
    
    # Если не нашли — просто обрезаем по слову
    last_space = truncated.rfind(' ')
    if last_space > max_len // 2:
        return truncated[:last_space].strip() + "..."
    
    return truncated.strip() + "..."


def send_split_message(bot, chat_id, text: str, max_parts: int = 5):
    """
    Отправляет длинный текст частями (до max_parts сообщений)
    Разбивает по предложениям, чтобы не обрывать мысли
    """
    if not text:
        return
    
    # Если текст короткий — отправляем как есть
    if len(text) <= 1500:
        bot.send_message(chat_id, text, parse_mode="HTML")
        return
    
    # Разбиваем по абзацам (двойной перенос строки)
    paragraphs = text.split('\n\n')
    
    messages = []
    current_msg = ""
    
    for para in paragraphs:
        if not para.strip():
            continue
        
        # Если абзац влезает в текущее сообщение
        if len(current_msg) + len(para) + 2 <= 1500:
            current_msg += para + '\n\n'
        else:
            # Если текущее сообщение не пустое — сохраняем его
            if current_msg:
                messages.append(current_msg.strip())
            
            # Если абзац сам по себе длинный — разбиваем его
            if len(para) > 1500:
                # Разбиваем по предложениям
                sentences = para.split('. ')
                for sent in sentences:
                    if len(current_msg) + len(sent) + 2 <= 1500:
                        current_msg += sent + '. '
                    else:
                        if current_msg:
                            messages.append(current_msg.strip())
                        current_msg = sent + '. '
            else:
                current_msg = para + '\n\n'
    
    # Добавляем последнее сообщение
    if current_msg:
        messages.append(current_msg.strip())
    
    # Ограничиваем количество частей
    messages = messages[:max_parts]
    
    # Отправляем
    for i, msg in enumerate(messages, 1):
        prefix = f"({i}/{len(messages)})\n\n" if len(messages) > 1 else ""
        try:
            bot.send_message(chat_id, prefix + msg, parse_mode="HTML")
            time.sleep(0.5)  # Пауза чтобы не получить flood wait
        except Exception as e:
            logger.error(f"❌ Ошибка отправки части {i}: {str(e)[:100]}")
            break





def parse_score_from_text(text: str) -> int:
    """Извлекает оценку из текста"""
    patterns = [r'SCORE:\s*(\d+)', r'(\d+)\s*/\s*100', r'Оценка[:\s]*(\d+)', r'(\d+)\s*балл']
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m: return min(100, max(0, int(m.group(1))))
    return 50

def parse_status_from_text(text: str) -> str:
    """Извлекает статус из текста"""
    t = text.upper()
    if 'PASS' in t or 'ACCEPT' in t: return 'PASS'
    elif 'FAIL' in t or 'REJECT' in t: return 'FAIL'
    elif 'REVISION' in t or 'REVISE' in t: return 'REVISION'
    return 'UNKNOWN'

# ========== ОБРАБОТЧИКИ КОМАНД ==========

@bot.message_handler(commands=["start"])
def handle_start(m: Message):
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS:
        bot.send_message(m.chat.id, "❌ Доступ ограничен", parse_mode=None); return
    s = get_student_info(m.from_user.id)
    if s:
        bot.send_message(m.chat.id, f"👋 {s['full_name']}, отправь фото и нажми /check", parse_mode=None)
    else:
        bot.send_message(m.chat.id, "👋 Привет! /register Фамилия Имя Группа → 📸 фото → /check", parse_mode="HTML")

@bot.message_handler(commands=["register"])
def handle_register(m: Message):
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS: return
    parts = m.text.split(maxsplit=3)
    if len(parts) < 4:
        bot.send_message(m.chat.id, "❌ /register Фамилия Имя Группа", parse_mode=None); return
    name, group = f"{parts[1]} {parts[2]}", parts[3]
    register_student(m.from_user.id, name, group)
    if m.from_user.id not in user_sessions:
        user_sessions[m.from_user.id] = {'photos':[], 'name':'', 'group':''}
    user_sessions[m.from_user.id].update({'name':name, 'group':group})
    bot.send_message(m.chat.id, f"✅ {name} ({group}) — отправляй фото 📸", parse_mode="HTML")
    logger.info(f"📝 Регистрация: {name} ({group})")

@bot.message_handler(commands=["id"])
def handle_id(m: Message):
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS:
        bot.send_message(m.chat.id, "❌ Доступ ограничен", parse_mode=None); return
    bot.send_message(m.chat.id, f"🆔 Ваш Telegram ID:\n<code>{m.from_user.id}</code>", parse_mode="HTML")


@bot.message_handler(commands=["check"])
def handle_check(message: Message):
    """Проверяет загруженные фото с подробным отчётом"""
    user, chat_id = message.from_user, message.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    session = user_sessions.get(user.id)
    if not session or not session['photos']:
        bot.send_message(chat_id, "❌ Нет фото", parse_mode=None); return
    if not session['name'] or not session['group']:
        bot.send_message(chat_id, "❌ Сначала /register", parse_mode=None); return
    
    photos = session['photos']
    name, group = session['name'], session['group']
    
    # Сбрасываем флаг ожидания
    session['awaiting_confirmation'] = False
    
    logger.info(f"🔬 Проверка: {name} ({group}), {len(photos)} стр.")
    
    # 🔥 Спрашиваем подтверждение если мало фото
    if len(photos) < 3:
        bot.send_message(
            chat_id,
            f"⚠️ <b>Загружено только {len(photos)} фото.</b>\n\n"
            f"📌 Для полноценной проверки нужно минимум 3 страницы.\n\n"
            f"🤔 <b>Что делать?</b>\n"
            f"• Добавить ещё фото — отправляйте\n"
            f"• Проверить как есть — нажмите /check ещё раз",
            parse_mode="HTML"
        )
        return
    
    bot.send_message(
        chat_id,
        f"🔬 <b>Анализирую работу...</b>\n"
        f"📄 Страниц: {len(photos)}\n"
        f"⏳ Это займёт 1-2 минуты",
        parse_mode="HTML"
    )
    
    parsed = None
    
    try:
        result = check_lab_report(photos)
        if not result.get('success'):
            logger.warning(f"⚠️ Ошибка API")
            bot.send_message(chat_id, "😕 Ошибка проверки", parse_mode=None); return
        
        report_text = result['text']
        parsed = validator.parse_qwen_response(report_text)
        
        # 🔥 ФОРМИРУЕМ ПОДРОБНЫЙ ОТЧЁТ
        detailed_report = format_detailed_report(parsed)
        
        # Логирование
        logger.info(f"=== ОТЧЁТ ===")
        logger.info(f"Студент: {name} ({group})")
        logger.info(f"Работа: {parsed.get('title','N/A')[:50]}")
        logger.info(f"Оценка: {parsed['overall_score']}/100 | Статус: {parsed['status']}")
        logger.info(f"==============\n")
        
        save_report(user.id, name, group, parsed.get('title','Unknown'),
                   parsed['overall_score'], parsed['status'], len(photos))
        
        # 🔥 ОТПРАВЛЯЕМ ПОДРОБНЫЙ ОТЧЁТ
        send_split_message(bot, chat_id, detailed_report, max_parts=5)
        
        # 🔥 МЕНЮ ДАЛЬНЕЙШИХ ДЕЙСТВИЙ
        next_actions = (
            f"\n{'='*40}\n\n"
            f"📌 <b>ЧТО ДАЛЬШЕ?</b>\n\n"
            f"✅ <b>Работа проверена!</b>\n\n"
            f"💡 <b>Ваши варианты:</b>\n"
            f"• <b>Начать новую работу</b> — нажмите /reset\n"
            f"• <b>Посмотреть справку</b> — нажмите /help\n"
            f"• <b>Проверить другую работу</b> — отправьте новые фото"
        )
        
        bot.send_message(chat_id, next_actions, parse_mode="HTML")
        
        logger.info(f"✅ {name}: {parsed['overall_score']}/100")
        
        # Очищаем сессию
        user_sessions[user.id] = {
            'photos': [], 
            'name': name, 
            'group': group,
            'awaiting_confirmation': False,
            'total_pages_declared': 0,
        }
        
    except Exception as e:
        logger.error(f"❌ Ошибка: {type(e).__name__}: {str(e)[:100]}")
        bot.send_message(chat_id, "😕 Ошибка. Попробуйте ещё раз.", parse_mode=None)

@bot.message_handler(commands=["multipart"])
def handle_multipart(m: Message):
    """
    Начать загрузку большой работы частями.
    Использование: /multipart 3  (всего будет 3 части)
    """
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    try:
        parts = m.text.split()
        if len(parts) < 2:
            bot.send_message(
                chat_id,
                "❌ Формат: /multipart количество_частей\n"
                "Пример: /multipart 3",
                parse_mode=None
            )
            return
        
        total_parts = int(parts[1])
        if total_parts < 2 or total_parts > 10:
            bot.send_message(chat_id, "❌ Количество частей: от 2 до 10", parse_mode=None)
            return
        
        # Инициализируем сессию для multipart
        if user.id not in user_sessions:
            user_sessions[user.id] = {
                'photos': [], 
                'name': '', 
                'group': '',
                'checked_photos': [],
                'is_multipart': False,
                'total_parts': 0,
                'current_part': 0
            }
        
        session = user_sessions[user.id]
        session['is_multipart'] = True
        session['total_parts'] = total_parts
        session['current_part'] = 0
        session['photos'] = []
        session['checked_photos'] = []
        
        bot.send_message(
            chat_id,
            f"✅ <b>Режим большой работы активирован!</b>\n\n"
            f"📊 Всего частей: {total_parts}\n"
            f"📄 Текущая: 0 из {total_parts}\n\n"
            f"📸 <b>Как работать:</b>\n"
            f"1. Отправьте {MAX_PHOTOS_PER_CHECK} фото (часть 1)\n"
            f"2. Нажмите /checkpart — проверить текущую часть\n"
            f"3. Отправьте следующие {MAX_PHOTOS_PER_CHECK} фото (часть 2)\n"
            f"4. Нажмите /checkpart\n"
            f"5. Повторяйте пока не загрузите все {total_parts} частей\n"
            f"6. Нажмите /finalcheck — получить общую оценку",
            parse_mode="HTML"
        )
        
        logger.info(f"📦 Multipart режим: {session.get('name', 'Unknown')} — {total_parts} частей")
        
    except ValueError:
        bot.send_message(chat_id, "❌ Количество частей должно быть числом", parse_mode=None)

@bot.message_handler(commands=["checkpart"])
def handle_check_part(m: Message):
    """Проверяет текущую часть большой работы"""
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    session = user_sessions.get(user.id)
    if not session:
        bot.send_message(chat_id, "❌ Сначала /register", parse_mode=None); return
    
    if not session.get('is_multipart'):
        bot.send_message(
            chat_id,
            "❌ Это не большая работа.\n"
            "Используйте /multipart N для начала большой работы\n"
            "Или /check для обычной проверки",
            parse_mode=None
        )
        return
    
    photos = session['photos']
    if not photos:
        bot.send_message(chat_id, "❌ Нет фото. Отправьте сначала часть работы", parse_mode=None); return
    
    session['current_part'] += 1
    part_num = session['current_part']
    total = session['total_parts']
    
    bot.send_message(
        chat_id,
        f"🔬 Проверяю часть {part_num} из {total}...",
        parse_mode=None
    )
    
    try:
        # Проверяем только текущие фото
        result = check_lab_report(photos[:MAX_PHOTOS_PER_CHECK])
        if not result.get('success'):
            bot.send_message(chat_id, "😕 Ошибка проверки части", parse_mode=None); return
        
        report_text = result['text']
        parsed = validator.parse_qwen_response(report_text)
        
        # Сохраняем результаты части
        if 'part_results' not in session:
            session['part_results'] = []
        
        session['part_results'].append({
            'part': part_num,
            'score': parsed['overall_score'],
            'status': parsed['status'],
            'photos': len(photos)
        })
        
        # Перемещаем проверенные фото
        session['checked_photos'].extend(photos[:MAX_PHOTOS_PER_CHECK])
        session['photos'] = photos[MAX_PHOTOS_PER_CHECK:]  # Оставляем непроверенные
        
        # Отчёт по части
        part_report = (
            f"📋 <b>Часть {part_num}/{total}</b>\n"
            f"🏆 Оценка: {parsed['overall_score']}/100 ({parsed['status']})\n"
            f"📄 Фото: {len(photos[:MAX_PHOTOS_PER_CHECK])}\n\n"
        )
        
        if part_num < total:
            part_report += (
                f"✅ Часть {part_num} проверена!\n\n"
                f"📸 <b>Что дальше:</b>\n"
                f"• Отправьте следующие {MAX_PHOTOS_PER_CHECK} фото (часть {part_num + 1})\n"
                f"• Нажмите /checkpart\n"
                f"• Повторяйте пока не загрузите все {total} частей"
            )
        else:
            part_report += (
                f"✅ <b>Все {total} части загружены!</b>\n\n"
                f"🎯 Нажмите /finalcheck чтобы получить <b>общую оценку</b>"
            )
        
        bot.send_message(chat_id, part_report, parse_mode="HTML")
        logger.info(f"✅ Часть {part_num}/{total}: {parsed['overall_score']}/100")
        
    except Exception as e:
        logger.error(f"❌ Ошибка проверки части: {str(e)[:100]}")
        bot.send_message(chat_id, "😕 Ошибка проверки части", parse_mode=None)

@bot.message_handler(commands=["finalcheck"])
def handle_final_check(m: Message):
    """Итоговая проверка большой работы (все части)"""
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    session = user_sessions.get(user.id)
    if not session or not session.get('is_multipart'):
        bot.send_message(chat_id, "❌ Это не большая работа", parse_mode=None); return
    
    if 'part_results' not in session or not session['part_results']:
        bot.send_message(chat_id, "❌ Нет проверенных частей", parse_mode=None); return
    
    # Считаем среднюю оценку
    all_scores = [p['score'] for p in session['part_results']]
    avg_score = sum(all_scores) / len(all_scores)
    total_photos = sum(p['photos'] for p in session['part_results'])
    
    # Определяем статус
    if avg_score >= 70:
        status = "PASS"
    elif avg_score >= 60:
        status = "REVISION"
    else:
        status = "FAIL"
    
    # Формируем итоговый отчёт
    final_report = (
        f"📋 <b>ИТОГОВАЯ ОЦЕНКА</b>\n"
        f"👤 Студент: {session['name']} ({session['group']})\n"
        f"🏆 <b>Средний балл: {avg_score:.1f}/100</b> ({status})\n\n"
        f"📊 <b>По частям:</b>\n"
    )
    
    for part in session['part_results']:
        emoji = "✅" if part['score'] >= 70 else "⚠️" if part['score'] >= 60 else "❌"
        final_report += f"{emoji} Часть {part['part']}: {part['score']}/100\n"
    
    final_report += f"\n📄 Всего фото: {total_photos}"
    
    # Сохраняем в БД
    save_report(
        user.id, 
        session['name'], 
        session['group'], 
        f"Большая работа ({len(session['part_results'])} частей)",
        round(avg_score, 1),
        status,
        total_photos
    )
    
    bot.send_message(chat_id, final_report, parse_mode="HTML")
    logger.info(f"🎯 Итог: {session['name']} — {avg_score:.1f}/100 ({status})")
    
    # Очищаем сессию
    user_sessions[user.id] = {
        'photos': [], 
        'name': session['name'], 
        'group': session['group'],
        'checked_photos': [],
        'is_multipart': False,
        'total_parts': 0,
        'current_part': 0
    }
@bot.message_handler(commands=["clear"])
def handle_clear(m: Message):
    """Очистить текущие фото (но сохранить сессию)"""
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    session = user_sessions.get(user.id)
    if not session:
        bot.send_message(chat_id, "❌ Нет активной сессии", parse_mode=None); return
    
    count = len(session['photos'])
    session['photos'] = []
    
    bot.send_message(
        chat_id,
        f"✅ Удалено {count} фото.\n"
        f"📄 Можете отправить новые",
        parse_mode=None
    )

@bot.message_handler(commands=["del", "remove"])
def handle_delete_page(m: Message):
    """Удаляет страницу: /del 2"""
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    try:
        parts = m.text.split()
        if len(parts) < 2:
            bot.send_message(chat_id, "❌ /del номер", parse_mode=None); return
        page_num = int(parts[1])
    except ValueError:
        bot.send_message(chat_id, "❌ Номер должен быть числом", parse_mode=None); return
    
    session = user_sessions.get(user.id)
    if not session or not session['photos']:
        bot.send_message(chat_id, "📭 Нет фото", parse_mode=None); return
    
    total = len(session['photos'])
    if page_num < 1 or page_num > total:
        bot.send_message(chat_id, f"❌ Страница {page_num} не найдена (всего: {total})", parse_mode=None); return
    
    logger.info(f"🗑️ {session['name']} удалил страницу {page_num} из {total}")
    session['photos'].pop(page_num - 1)
    
    bot.send_message(chat_id, f"✅ Страница {page_num} удалена.\n📄 Осталось: {len(session['photos'])}", parse_mode=None)

@bot.message_handler(commands=["reset", "cancel"])
def handle_reset(m: Message):
    """Сбрасывает сессию"""
    user, chat_id = m.from_user, m.chat.id
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS: return
    
    session = user_sessions.get(user.id)
    if session and session['photos']:
        count = len(session['photos'])
        name = session.get('name', '')
        group = session.get('group', '')
        user_sessions[user.id] = {
            'photos': [], 
            'name': '', 
            'group': '',
            'awaiting_confirmation': False,  # Ждём подтверждения "все ли фото?"
            'total_pages_declared': 0,  # Сколько студент сказал страниц
        }




        bot.send_message(chat_id, f"❌ Сброшено. Удалено {count} фото", parse_mode=None)
    else:
        bot.send_message(chat_id, "✅ Нечего сбрасывать", parse_mode=None)

@bot.message_handler(commands=["help"])
def handle_help(m: Message):
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS: 
        return
    
    bot.send_message(
        m.chat.id,
        "📖 <b>ПОЛНАЯ ИНСТРУКЦИЯ</b>\n\n"
        
        "🔑 <b>РЕГИСТРАЦИЯ:</b>\n"
        "/register Фамилия Имя Группа\n"
        "📌 ВАЖНО: Фамилия КАК В ЖУРНАЛЕ!\n\n"
        
        "📸 <b>ЗАГРУЗКА РАБОТЫ:</b>\n"
        "1. Отправляйте фото по одному\n"
        "2. Бот сам посчитает страницы\n"
        "3. После 5 фото бот спросит: 'Все ли страницы?'\n"
        "4. Ответьте:\n"
        "   • Да — нажмите /check\n"
        "   • Нет — отправляйте следующие фото\n\n"
        
        "✅ <b>ПРОВЕРКА:</b>\n"
        "/check — проверить загруженные фото\n"
        "Бот выдаст подробный отчёт с:\n"
        "• Оценкой по 16 критериям\n"
        "• Рекомендациями по английским терминам\n"
        "• Конкретными советами по улучшению\n\n"
        
        "🔄 <b>ДОПОЛНИТЕЛЬНЫЕ КОМАНДЫ:</b>\n"
        "/reset — начать новую работу\n"
        "/del N — удалить страницу N\n"
        "/clear — очистить все фото\n"
        "/status — показать сколько фото загружено\n\n"
        
        "💡 <b>СОВЕТЫ:</b>\n"
        "• Минимум 3 страницы для проверки\n"
        "• Максимум 5 фото за раз\n"
        "• Для больших работ: /multipart N",
        
        parse_mode="HTML"
    )




@bot.message_handler(content_types=["photo"])
def handle_photo(m: Message):
    """Принимает фото"""
    
    # 🔥 ПРОВЕРКА: если преподаватель в режиме отправки студенту
    if m.from_user.id in ADMIN_IDS:
        session = user_sessions.get(m.from_user.id, {})
        if session.get('temp_student_id'):
            # Это фото для отправки студенту!
            try:
                f = bot.get_file(m.photo[-1].file_id)
                data = bot.download_file(f.file_path)
                compressed = compress_and_rotate(data)
                
                if 'temp_photos' not in session:
                    session['temp_photos'] = []
                
                session['temp_photos'].append(compressed)
                cnt = len(session['temp_photos'])
                
                bot.send_message(
                    m.chat.id,
                    f"✅ Фото {cnt} сохранено для студента {session['temp_student_id']}\n"
                    f"📄 Всего: {cnt}\n\n"
                    f"🤔 Ещё фото или /analyze_and_send",
                    parse_mode=None
                )
                return  # ← ← ← ВАЖНО! Выходим, не идём дальше
                
            except Exception as e:
                logger.error(f"❌ Ошибка: {str(e)[:100]}")
                bot.send_message(m.chat.id, f"😕 Ошибка", parse_mode=None)
                return
    
    # ← ← ← Обычная обработка для студентов
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS:
        bot.send_message(m.chat.id, "❌ Доступ ограничен", parse_mode=None); return


    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS:
        bot.send_message(m.chat.id, "❌ Доступ ограничен", parse_mode=None); return
    
    try:
        f = bot.get_file(m.photo[-1].file_id)
        data = bot.download_file(f.file_path)
        compressed = compress_and_rotate(data)
        
        if m.from_user.id not in user_sessions:
            user_sessions[m.from_user.id] = {
                'photos': [], 
                'name': '', 
                'group': '',
                'awaiting_confirmation': False,
                'total_pages_declared': 0,
            }
        
        session = user_sessions[m.from_user.id]
        
        # Если ждём подтверждения — это новые фото после вопроса
        if session.get('awaiting_confirmation'):
            # Сбрасываем флаг и добавляем фото
            session['awaiting_confirmation'] = False
            session['photos'].append(compressed)
            
            cnt = len(session['photos'])
            bot.send_message(
                m.chat.id,
                f"✅ Стр. {cnt} добавлена.\n\n"
                f"📊 <b>Всего загружено: {cnt} фото</b>\n\n"
                f"🤔 <b>Это все страницы работы?</b>\n\n"
                f"• <b>Да</b> — нажмите /check\n"
                f"• <b>Нет</b> — отправляйте следующие фото",
                parse_mode="HTML"
            )
            return
        
        session['photos'].append(compressed)
        cnt = len(session['photos'])
        
        # После каждых 5 фото спрашиваем
        if cnt % MAX_PHOTOS_PER_CHECK == 0:
            session['awaiting_confirmation'] = True
            
            bot.send_message(
                m.chat.id,
                f"✅ Стр. {cnt} сохранена.\n\n"
                f"📊 <b>Загружено: {cnt} фото</b>\n\n"
                f"🤔 <b>Это все страницы?</b>\n\n"
                f"• <b>Да</b> — нажмите /check\n"
                f"• <b>Нет, ещё есть</b> — отправляйте следующие фото\n"
                f"• <b>Нет, это большая работа</b> — нажмите /multipart N",
                parse_mode="HTML"
            )
        else:
            remaining = MAX_PHOTOS_PER_CHECK - cnt
            
            hint = "" if session.get('name') else "\n\n⚠️ <b>Сначала /register Фамилия Имя Группа</b>"
            
            bot.send_message(
                m.chat.id,
                f"✅ Стр. {cnt} сохранена.\n"
                f"📄 <b>Всего: {cnt}</b>\n"
                f"📥 Можно добавить ещё {remaining} фото\n\n"
                f"🤔 <b>Что дальше?</b>\n"
                f"• Ещё фото — отправляйте\n"
                f"• {remaining == 1 and 'Последнее фото' or 'Готово'} — нажмите /check{hint}",
                parse_mode="HTML"
            )
            
    except Exception as e:
        logger.error(f"❌ Ошибка загрузки: {str(e)[:100]}")
        bot.send_message(m.chat.id, f"😕 Ошибка: {str(e)[:50]}", parse_mode=None)
@bot.message_handler(commands=["send_to_student"])
def handle_send_to_student(message: Message):
    logger.info(f"📥 Получена команда /send_to_student от {message.from_user.id}")
    logger.info(f"🔑 ADMIN_IDS: {ADMIN_IDS}")
    logger.info(f"✅ В ADMIN_IDS: {message.from_user.id in ADMIN_IDS}")
    
    user, chat_id = message.from_user, message.chat.id
    
    # Только преподаватели (админы) могут использовать
    if user.id not in ADMIN_IDS:
        logger.warning(f"❌ Пользователь {user.id} не в ADMIN_IDS")
        bot.send_message(chat_id, "❌ Только преподаватели", parse_mode=None)
        return
    
    
    
    """
    Преподаватель отправляет результат проверки студенту по ID.
    
    Использование:
    1. /send_to_student 123456789
    2. Отправить фото работы (1-5 фото)
    3. /analyze_and_send — проанализировать и отправить студенту
    """
    user, chat_id = message.from_user, message.chat.id
    
    # Только преподаватели (админы) могут использовать
    if user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Только преподаватели", parse_mode=None)
        return
    
    try:
        parts = message.text.split()
        if len(parts) < 2:
            bot.send_message(
                chat_id,
                "❌ Формат: /send_to_student student_id\n"
                "Пример: /send_to_student 123456789\n\n"
                "📌 После этого отправьте фото работы и нажмите /analyze_and_send",
                parse_mode=None
            )
            return
        
        student_id = int(parts[1])
        
        # Сохраняем ID студента во временной сессии преподавателя
        if 'temp_student_id' not in user_sessions:
            user_sessions[user.id] = {}
        
        user_sessions[user.id]['temp_student_id'] = student_id
        user_sessions[user.id]['temp_photos'] = []
        
        bot.send_message(
            chat_id,
            f"✅ <b>Готов к отправке студенту {student_id}</b>\n\n"
            f"📸 <b>Что дальше:</b>\n"
            f"1. Отправьте фото работы (1-5 фото)\n"
            f"2. Нажмите /analyze_and_send — бот проверит и отправит студенту",
            parse_mode="HTML"
        )
        
        logger.info(f"📤 Преподаватель {user.id} готовит проверку для студента {student_id}")
        
    except ValueError:
        bot.send_message(chat_id, "❌ ID должен быть числом", parse_mode=None)
    except Exception as e:
        logger.error(f"❌ Ошибка: {str(e)[:100]}")
        bot.send_message(chat_id, "😕 Ошибка. Попробуйте ещё раз", parse_mode=None)


@bot.message_handler(commands=["analyze_and_send"])
def handle_analyze_and_send(message: Message):
    """Анализирует работу и отправляет результат студенту"""
    user, chat_id = message.from_user, message.chat.id
    
    if user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Только преподаватели", parse_mode=None)
        return
    
    # Получаем временную сессию
    session = user_sessions.get(user.id, {})
    student_id = session.get('temp_student_id')
    photos = session.get('temp_photos', [])
    
    if not student_id:
        bot.send_message(
            chat_id,
            "❌ Сначала /send_to_student student_id",
            parse_mode=None
        )
        return
    
    if not photos:
        bot.send_message(
            chat_id,
            "❌ Нет фото. Отправьте сначала фото работы",
            parse_mode=None
        )
        return
    
    bot.send_message(
        chat_id,
        f"🔬 <b>Анализирую работу...</b>\n"
        f"📄 Страниц: {len(photos)}\n"
        f"📤 Отправлю студенту: {student_id}",
        parse_mode="HTML"
    )
    
    try:
        # Анализируем работу
        result = check_lab_report(photos)
        if not result.get('success'):
            bot.send_message(chat_id, "😕 Ошибка проверки", parse_mode=None)
            return
        
        report_text = result['text']
        parsed = validator.parse_qwen_response(report_text)
        
        # Формируем подробный отчёт
        detailed_report = format_detailed_report(parsed)
        
        # Добавляем информацию о преподавателе
        teacher_name = f"{user.first_name} {user.last_name or ''}".strip()
        detailed_report += f"\n\n{'='*40}\n"
        detailed_report += f"👨‍🏫 <b>Проверил:</b> {teacher_name}\n"
        detailed_report += f"📅 <b>Дата:</b> {time.strftime('%d.%m.%Y %H:%M')}"
        
        # Отправляем СТУДЕНТУ (не преподавателю!)
        try:
            send_split_message(bot, student_id, detailed_report, max_parts=5)
            
            # Уведомляем преподавателя
            bot.send_message(
                chat_id,
                f"✅ <b>Результат отправлен студенту {student_id}</b>\n\n"
                f"🏆 Оценка: {parsed['overall_score']}/100 ({parsed['status']})\n"
                f"📄 Страниц: {len(photos)}",
                parse_mode="HTML"
            )
            
            logger.info(f"✅ Отправлено студенту {student_id}: {parsed['overall_score']}/100")
            
            # Сохраняем в БД
            save_report(
                student_id,
                f"Проверено преподавателем",
                "Неизвестно",
                parsed.get('title', 'Lab Work'),
                parsed['overall_score'],
                parsed['status'],
                len(photos)
            )
            
        except Exception as e:
            error_msg = str(e)
            if "bot was blocked" in error_msg.lower():
                bot.send_message(
                    chat_id,
                    f"❌ <b>Студент {student_id} заблокировал бота!</b>\n\n"
                    f"📌 Попросите студента:\n"
                    f"1. Разблокировать бота @{bot.get_me().username}\n"
                    f"2. Нажать /start",
                    parse_mode="HTML"
                )
            elif "chat not found" in error_msg.lower():
                bot.send_message(
                    chat_id,
                    f"❌ <b>Студент {student_id} никогда не общался с ботом!</b>\n\n"
                    f"📌 Попросите студента:\n"
                    f"1. Найти бота @{bot.get_me().username}\n"
                    f"2. Нажать /start",
                    parse_mode="HTML"
                )
            else:
                bot.send_message(
                    chat_id,
                    f"❌ Ошибка отправки: {str(e)[:100]}",
                    parse_mode=None
                )
            logger.error(f"❌ Не удалось отправить студенту {student_id}: {str(e)[:100]}")
        
        # Очищаем временную сессию
        if user.id in user_sessions:
            user_sessions[user.id]['temp_student_id'] = None
            user_sessions[user.id]['temp_photos'] = []
        
    except Exception as e:
        logger.error(f"❌ Ошибка: {str(e)[:100]}")
        bot.send_message(chat_id, "😕 Ошибка. Попробуйте ещё раз", parse_mode=None)


# Обработчик фото для режима отправки студенту
@bot.message_handler(content_types=["photo"])
def handle_photo_for_student(message: Message):
    """Принимает фото когда преподаватель в режиме отправки студенту"""
    user = message.from_user
    
    # Только если это преподаватель и есть temp_student_id
    if user.id not in ADMIN_IDS:
        return
    
    session = user_sessions.get(user.id, {})
    if not session.get('temp_student_id'):
        return  # Не в режиме отправки, обрабатываем обычным хендлером
    
    try:
        f = bot.get_file(message.photo[-1].file_id)
        data = bot.download_file(f.file_path)
        compressed = compress_and_rotate(data)
        
        if 'temp_photos' not in session:
            session['temp_photos'] = []
        
        session['temp_photos'].append(compressed)
        cnt = len(session['temp_photos'])
        
        bot.send_message(
            message.chat.id,
            f"✅ Фото {cnt} сохранено.\n\n"
            f"📄 Всего: {cnt}\n\n"
            f"🤔 <b>Что дальше?</b>\n"
            f"• Ещё фото — отправляйте\n"
            f"• Готово — нажмите /analyze_and_send",
            parse_mode="HTML"
        )
        
    except Exception as e:
        logger.error(f"❌ Ошибка: {str(e)[:100]}")
        bot.send_message(message.chat.id, f"😕 Ошибка", parse_mode=None)



@bot.message_handler(content_types=["text"])
def handle_text(m: Message):
    if m.from_user.id not in ALLOWED_USERS and m.from_user.id not in ADMIN_IDS: return
    if not m.text.startswith('/') and m.from_user.id in user_sessions and user_sessions[m.from_user.id]['photos']:
        bot.send_message(m.chat.id, f"✅ Текст принят. Нажми /check", parse_mode="HTML"); return
    bot.send_message(m.chat.id, "🤔 Команды: /register, /check, /help", parse_mode=None)

# ========== ЗАПУСК ==========
if __name__ == "__main__":
    try:
        bot.polling(none_stop=True, interval=0, timeout=20, long_polling_timeout=20)
    except KeyboardInterrupt:
        logger.info("🛑 Остановлен")
    except Exception as e:
        logger.error(f"❌ {type(e).__name__}: {str(e)[:100]}")
