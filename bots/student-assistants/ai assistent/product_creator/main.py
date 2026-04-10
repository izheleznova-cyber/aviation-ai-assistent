import asyncio
import logging
import threading
import time
import base64  # ← ДОБАВЬ ЭТУ СТРОКУ

import telebot
from telebot.types import Message

from config import settings
from openai_client import get_ai_response, analyze_image, transcribe_voice
from database import (
    add_user, 
    add_request_stats, 
    get_user_stats, 
    get_all_stats,
    check_rate_limit,
    check_spam_limit
)


# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def await_async(coro):
    """Запускает async-функцию в синхронном коде."""
    import asyncio
    try:
        # Пробуем использовать существующий event loop
        loop = asyncio.get_event_loop()
    except RuntimeError:
        # Если нет — создаём новый
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    if loop.is_running():
        # Если loop уже запущен (в telebot), используем run_until_complete
        return asyncio.run_coroutine_threadsafe(coro, loop).result()
    else:
        return loop.run_until_complete(coro)


def escape_telegram_text(text: str) -> str:
    """Убирает markdown-разметку из текста для Telegram."""
    import re
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)  # [текст](url) → текст
    text = text.replace('**', '')   # убираем **жирный**
    text = text.replace('*', '')    # убираем *курсив*
    text = text.replace('`', '')    # убираем `код`
    return text

# ========== НАСТРОЙКИ ==========



# Настройки
ADMIN_IDS = [2042999729]  # Твой ID

# ID студентов, которым разрешён доступ
ALLOWED_USERS = {
    1045692596,  # Сарсенбаева Аида группа БПЛА24-4
    1085467692,  # Ринатов Әділ из группы БПЛА-24-4
    1107523388,  # Каримов Эльдар,группа БПЛА-24-2
    1303405977,  # Студент 1
    1477461007,  # Студент 2
    1858539665,  # М.Қойшыбай, грурпа ДО-БПЛА-24-2
    6042991689,  # Раманкул Актолкын
    618123686,   # Студент 3
    623388430,   # Югай Артем, группа bpla 24-4  
    831135270,   # Студент 4
    8421691646,  # Шопанова, 
    8642367340,  # Мұқан Бпла24-4
    8766630762,  # Назаров Алишер,группа  bpla-24-4
    958263793,   #  Гусейнов Ильхан DO-BPLA-24/2'
    7338249703, # Vitaliy
    5258785156 , #Кумарбек Мухаммедәлі
    2042999729,  #Irina  
    917908877,   # adil.edil
    1803146021, # Бычков Данил

   }
# Логирование
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = telebot.TeleBot(settings.telegram_token, parse_mode=None)

# Для уведомления "Думаю..."
thinking_messages = {}

def escape_telegram_text(text: str) -> str:
    """Убирает markdown-разметку из текста."""
    import re
    # Убираем markdown ссылки [текст](url) → оставляем только текст
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Убираем **жирный** → просто текст
    text = text.replace('**', '')
    # Убираем *курсив*
    text = text.replace('*', '')
    # Убираем `код`
    text = text.replace('`', '')
    return text


def send_thinking_message(chat_id, delay=10):
    """Отправляет '🤔 Думаю...' через delay секунд."""
    time.sleep(delay)
    if chat_id in thinking_messages and not thinking_messages[chat_id].get('completed', False):
        try:
            msg = bot.send_message(chat_id, "🤔 <i>Думаю...</i>", parse_mode=None)
            thinking_messages[chat_id]['message_id'] = msg.message_id
        except:
            pass

# ========== ОБРАБОТЧИКИ КОМАНД ==========

@bot.message_handler(commands=["start"])
def handle_start(message: Message) -> None:
    """Приветствие + регистрация."""
    user = message.from_user
    chat_id = message.chat.id
    add_user(user.id, user.username or "", user.first_name or "")
    
# 🔒 ПРОВЕРКА ДОСТУПА
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(
        chat_id,
        f"❌ Доступ только для студентов группы.\n\n"
        f"Ваш ID: `{user.id}`\n"
        f"Отправьте его преподавателю для добавления в список.",
        parse_mode="Markdown"  # ← Чтобы ID выделилось жирным
    )
    logger.warning("⛔ Отказано в доступе: user_id=%s", user.id)
    return  


    logger.info("student_helper: /start от user_id=%s", user.id)
    bot.send_message(
        message.chat.id,
        "🎓 <b>Привет! Я NoPainNoGane</b> - твой помощник!\n\n"
        "🐍 Python | 📚 GitHub | 🐧 Ubuntu | 📊 Colab\n\n"
        "💡 Отправь вопрос по коду или ошибке!\n"
        "📊 /mystats - твоя статистика"
    )

@bot.message_handler(commands=["help"])
def handle_help(message: Message) -> None:
    """Справка."""
    bot.send_message(
        message.chat.id,
        "📖 <b>Как использовать:</b>\n\n"
        "📝 <b>Текст:</b>\n"
        "• Отправь текст ошибки Python\n"
        "• Спроси про Git команду\n"
        "• Задай вопрос по Ubuntu/Colab\n\n"
        "📷 <b>Скриншоты:</b>\n"
        "• Отправь скриншот ошибки\n"
        "• Я распознаю текст и объясню!\n\n"
        "🎤 <b>Голосовые:</b>\n"
        "• Запиши голосовое сообщение 🎙️\n"
        "• Я распознаю речь и отвечу!\n"
        "• Говори чётко, на русском 🗣️\n\n"
        "📊 <b>Команды:</b>\n"
        "/mystats - твоя статистика\n"
        "/usage - расход токенов 💰\n"
        "/help - эта справка\n\n"
        "💡 <b>Лимит:</b> 20 запросов в день"
    )

@bot.message_handler(commands=["mystats"])
def handle_my_stats(message: Message) -> None:
    """Статистика пользователя."""
    stats = get_user_stats(message.from_user.id)
    text = (
        f"📊 <b>Твоя статистика:</b>\n\n"
        f"📝 Запросов всего: {stats['total_requests']}\n"
        f"🔤 Токенов: {stats['total_tokens']}\n"
        f"📅 Сегодня: {stats['today_requests']}/20\n\n"
        f"💡 Лимит: 20 запросов/день"
    )
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=["stats"])

def handle_student_question(message: Message) -> None:
    """Обработка вопросов."""
    user = message.from_user
    chat_id = message.chat.id
    question = (message.text or "").strip()
    

    user_id = user.id
    username = user.username or "unknown"

    # 🔒 ПРОВЕРКА ДОСТУПА (добавь это!)
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(
            chat_id,
            "❌ Доступ только для студентов группы.\n\n"
            "Если вы студент, обратитесь к преподавателю для добавления в список.",
            parse_mode=None
        )
        logger.warning("⛔ Отказано в доступе: user_id=%s", user.id)
        return

def handle_all_stats(message: Message) -> None:
    """Статистика всех (только админ)."""
    if message.from_user.id not in ADMIN_IDS:
        bot.send_message(message.chat.id, "❌ Только для админа!")
        return
    all_stats = get_all_stats()
    text = "📊 <b>Все студенты:</b>\n\n"
    for i, u in enumerate(all_stats[:10], 1):
        name = u['username'] or u['first_name'] or f"User {u['user_id']}"
        text += f"{i}. {name}: {u['total_requests']} запросов, {u['total_tokens']} токенов\n"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=["usage"])
def handle_usage(message: Message) -> None:
    """Показать расход токенов и примерную стоимость."""
    user = message.from_user
    chat_id = message.chat.id
    
    # 🔒 Проверка доступа
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    stats = get_user_stats(user.id)
    
    # 💰 Цены OpenAI (на март 2026, примерные)
    PRICE_PER_1K_INPUT = 0.00015    # gpt-4o-mini: входные токены
    PRICE_PER_1K_OUTPUT = 0.00060   # gpt-4o-mini: выходные токены
    PRICE_VISION_PER_IMG = 0.0025   # gpt-4o: анализ изображения
    
    # Считаем примерную стоимость
    # (упрощённо: считаем все токены как текстовые)
    estimated_cost = (stats['total_tokens'] / 1000) * PRICE_PER_1K_OUTPUT
    
    text = (
        f"💰 <b>Твой расход:</b>\n\n"
        f"📊 Токенов всего: {stats['total_tokens']:,}\n"
        f"📝 Запросов: {stats['total_requests']}\n"
        f"📅 Сегодня: {stats['today_requests']}/20\n\n"
        f"💵 Примерная стоимость: <b>${estimated_cost:.4f}</b>\n"
        f"<i>(gpt-4o-mini, без учёта скриншотов)</i>\n\n"
        f"🔹 Лимит: 20 запросов/день"
    )
    
    bot.send_message(chat_id, text, parse_mode="HTML")


@bot.message_handler(commands=["admin_usage"])
def handle_admin_usage(message: Message) -> None:
    """Общий расход по всем студентам (только админ)."""
    if message.from_user.id not in ADMIN_IDS:
        bot.send_message(message.chat.id, "❌ Только для админа!", parse_mode=None)
        return
    
    all_stats = get_all_stats()
    
    total_tokens = sum(u['total_tokens'] for u in all_stats)
    total_requests = sum(u['total_requests'] for u in all_stats)
    
    # Примерная стоимость
    estimated_total = (total_tokens / 1000) * 0.0006
    
    text = f"📊 <b>Общая статистика:</b>\n\n"
    text += f"👥 Студентов: {len(all_stats)}\n"
    text += f"📝 Запросов всего: {total_requests}\n"
    text += f"🔤 Токенов всего: {total_tokens:,}\n"
    text += f"💵 Примерная стоимость: <b>${estimated_total:.4f}</b>\n\n"
    text += "<b>Топ-5 студентов:</b>\n"
    
    for i, u in enumerate(sorted(all_stats, key=lambda x: x['total_tokens'], reverse=True)[:5], 1):
        name = u['username'] or u['first_name'] or f"User {u['user_id']}"
        cost = (u['total_tokens'] / 1000) * 0.0006
        text += f"{i}. {name}: {u['total_tokens']:,} токенов (~${cost:.4f})\n"
    
    bot.send_message(message.chat.id, text, parse_mode="HTML")

@bot.message_handler(commands=["spending"])
def handle_spending(message: Message) -> None:
    """Показать расход по дням."""
    user = message.from_user
    chat_id = message.chat.id
    
    # 🔒 Проверка доступа
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    # Только админ видит детализацию
    if user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Детальная статистика расходов — только для преподавателя.", parse_mode=None)
        return
    
    spending = get_daily_spending(user.id, days=7)
    
    total_cost = sum(d['estimated_cost'] for d in spending)
    total_tokens = sum(d['tokens'] for d in spending)
    
    text = f"💰 <b>Расход за 7 дней:</b>\n\n"
    
    for day in spending:
        emoji = "🔹" if day['requests'] > 0 else "⚪"
        text += f"{emoji} {day['date']}: {day['requests']} запросов, {day['tokens']:,} токенов (~${day['estimated_cost']:.4f})\n"
    
    text += f"\n<b>Итого:</b> {total_tokens:,} токенов (~${total_cost:.4f})"
    
    bot.send_message(chat_id, text, parse_mode="HTML")

@bot.message_handler(commands=["budget"])
def handle_budget(message: Message) -> None:
    """Показать личный бюджет и расход."""
    user = message.from_user
    chat_id = message.chat.id
    
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        return
    
    stats = get_user_stats(user.id)
    
    # Лимиты
    MAX_REQUESTS_PER_DAY = 20
    MAX_TOKENS_PER_DAY = 10000
    ESTIMATED_DAILY_BUDGET = 0.50  # $0.50 в день на студента
    
    # Текущий расход
    today_tokens = ...  # можно добавить функцию get_today_tokens()
    estimated_cost = (today_tokens / 1_000_000) * 0.60
    
    text = (
        f"💰 <b>Твой бюджет:</b>\n\n"
        f"📊 Запросов сегодня: {stats['today_requests']}/{MAX_REQUESTS_PER_DAY}\n"
        f"🔤 Токенов сегодня: ~{today_tokens:,}/{MAX_TOKENS_PER_DAY:,}\n"
        f"💵 Примерный расход: ${estimated_cost:.4f} из ~${ESTIMATED_DAILY_BUDGET:.2f}\n\n"
        f"<i>Цены ориентировочные, точные данные — у преподавателя.</i>"
    )
    
    bot.send_message(chat_id, text, parse_mode="HTML")
# ========== ОБРАБОТЧИК ТЕКСТОВЫХ СООБЩЕНИЙ ==========

@bot.message_handler(content_types=["text"])
def handle_student_question(message: Message) -> None:
    """Обработка вопросов."""
    user = message.from_user
    question = (message.text or "").strip()
    chat_id = message.chat.id

    user_id = user.id
    username = user.username or "unknown"
    
    # 🔒 ПРОВЕРКА ДОСТУПА - ДОБАВЬ ЭТО:
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(
            chat_id,
            "❌ Доступ только для студентов группы.\n\n"
            f"Ваш ID: {user.id}\n"
            "Отправьте его преподавателю для добавления.",
            parse_mode=None
        )
        logger.warning("⛔ Отказано в доступе: user_id=%s", user.id)
        return  # ← ВАЖНО: выходим из функции!


    # Пропускаем пустые и команды
    if not question or question.startswith("/"):
        return

    logger.info("📥 Вопрос от user_id=%s: %r", user.id, question[:100])

    # Регистрация пользователя
    try:
        add_user(user.id, user.username or "", user.first_name or "")
    except Exception as e:
        logger.error("❌ Ошибка add_user: %s", e)


    # Показываем "печатает..."
    bot.send_chat_action(chat_id, "typing")
    
    # Запускаем таймер "Думаю..."
    thinking_messages[chat_id] = {'completed': False, 'message_id': None}
    threading.Thread(target=send_thinking_message, args=(chat_id, 10), daemon=True).start()
    
    try:
        # Запрос к AI
        logger.info("🤖 Запрос к OpenAI...")
        response_data = asyncio.run(get_ai_response(question))
        logger.info("✅ Ответ получен: %d токенов", response_data.get('total_tokens', 0))
        logger.info("✅ [USER:%s@%s] Ответ GPT: %d токенов", 
            user.id, 
            user.username or "unknown", 
            response_data.get('total_tokens', 0))
        
        
        
        # Помечаем как завершённый
        thinking_messages[chat_id]['completed'] = True
        
        # Удаляем "Думаю..." если было
        if thinking_messages[chat_id].get('message_id'):
            try:
                bot.delete_message(chat_id, thinking_messages[chat_id]['message_id'])
            except:
                pass
        
        # Сохраняем статистику
        try:
            add_request_stats(
                user.id,
                response_data.get('prompt_tokens', 0),
                response_data.get('completion_tokens', 0),
                response_data.get('total_tokens', 0)
            )
        except Exception as e:
            logger.error("❌ Ошибка save stats: %s", e)
        
        # Отправляем ответ
        bot.send_message(chat_id, response_data.get('text', '❌ Нет ответа'), parse_mode=None)
        logger.info("✅ Ответ отправлен: user_id=%s", user.id)
        
    except Exception as e:
        logger.error("❌ Критическая ошибка: %s", e)
        thinking_messages[chat_id]['completed'] = True
        bot.send_message(chat_id, f"😕 Ошибка: {e}")
    
    finally:
        # Чистим
        if chat_id in thinking_messages:
            del thinking_messages[chat_id]

@bot.message_handler(content_types=["photo"])
def handle_photo(message: Message) -> None:
    """Обработка скриншотов."""
    user = message.from_user
    chat_id = message.chat.id
    
    logger.info("📷 [1/7] Скриншот от user_id=%s", user.id)  # ← ДОБАВЛЕНО
    
    # Регистрация пользователя
    logger.info("📝 [2/7] Регистрация пользователя...")  # ← ДОБАВЛЕНО
    try:
        add_user(user.id, user.username or "", user.first_name or "")
        logger.info("✅ Пользователь зарегистрирован")  # ← ДОБАВЛЕНО
    except Exception as e:
        logger.error("❌ Ошибка add_user: %s", e)
    
    logger.info("✅ [5/7] Лимиты пройдены, начинаю анализ...")  # ← ДОБАВЛЕНО
    
    # Показываем "печатает..."
    bot.send_chat_action(chat_id, "typing")
    bot.send_message(chat_id, "🔍 Анализирую скриншот...", parse_mode=None)
    
    try:
        # Скачиваем последнее фото
        logger.info("📥 [6/7] Загрузка фото из Telegram...")  # ← ДОБАВЛЕНО
        file_info = bot.get_file(message.photo[-1].file_id)
        logger.info("✅ File info получен: %s", file_info.file_id)  # ← ДОБАВЛЕНО
        file_data = bot.download_file(file_info.file_path)
        logger.info("✅ Фото загружено: %d байт", len(file_data))  # ← ДОБАВЛЕНО
        
        # Анализируем через GPT-4o
        logger.info("🤖 [7/7] Отправка в GPT-4o...")  # ← ДОБАВЛЕНО
        response_data = asyncio.run(analyze_image(file_data, "Что на этом скриншоте? Объясни ошибку и как исправить."))
        logger.info("✅ Анализ завершён: %d токенов", response_data.get('total_tokens', 0))
        
        # Сохраняем статистику
        try:
            add_request_stats(
                user.id,
                response_data.get('prompt_tokens', 0),
                response_data.get('completion_tokens', 0),
                response_data.get('total_tokens', 0)
            )
        except Exception as e:
            logger.error("❌ Ошибка stats: %s", e)
        
        # Очищаем текст и отправляем
        clean_text = escape_telegram_text(response_data.get('text', '❌ Не удалось проанализировать'))
        bot.send_message(chat_id, clean_text, parse_mode=None)
        logger.info("📤 Ответ отправлен пользователю!")
        
    except Exception as e:
        logger.error("❌ Критическая ошибка: %s", e)
        import traceback
        logger.error("Traceback: %s", traceback.format_exc())
        bot.send_message(chat_id, f"😕 Ошибка: {e}\n\nПопробуй отправить ещё раз!", parse_mode=None)

@bot.message_handler(content_types=["voice"])
def handle_voice(message: Message) -> None:
    """Обработка голосовых сообщений."""
    user = message.from_user
    chat_id = message.chat.id
    
    # 🔒 Проверка доступа
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(chat_id, "❌ Доступ только для студентов группы.", parse_mode=None)
        logger.warning("⛔ Отказано в доступе: user_id=%s", user.id)
        return
    
    logger.info("🎤 [1/8] Голосовое от user_id=%s", user.id)
    
    # Регистрация пользователя
    logger.info("📝 [2/8] Регистрация пользователя...")
    try:
        add_user(user.id, user.username or "", user.first_name or "")
        logger.info("✅ Пользователь зарегистрирован")
    except Exception as e:
        logger.error("❌ Ошибка add_user: %s", e)
    
    # Проверка лимитов
    logger.info("⏱️ [3/8] Проверка rate limit...")
    allowed, error_msg = check_rate_limit(user.id, max_per_day=20)
    if not allowed:
        logger.warning("⛔ Лимит превышен!")
        bot.send_message(chat_id, error_msg, parse_mode=None)
        return
    
    # ⚠️ Для голосовых НЕ проверяем spam limit (запись голоса = уже усилие)
    
    logger.info("✅ [4/8] Лимиты пройдены, начинаю обработку...")
    
    # Показываем "печатает..."
    bot.send_chat_action(chat_id, "typing")
    bot.send_message(chat_id, "🎧 <i>Распознаю голос...</i>", parse_mode="HTML")
    
    try:
        # Скачиваем голосовое
        logger.info("📥 [5/8] Загрузка аудио...")
        file_info = bot.get_file(message.voice.file_id)
        file_data = bot.download_file(file_info.file_path)
        logger.info("✅ Аудио загружено: %d байт", len(file_data))
        
        # Транскрибируем через Whisper
        logger.info("🤖 [6/8] Отправка в Whisper...")
        transcription = await_async(transcribe_voice(file_data))
        
        if not transcription.get('success'):
            bot.send_message(chat_id, "😕 Не удалось распознать речь. Попробуй говорить чётче или напиши текстом!", parse_mode=None)
            return
        
        recognized_text = transcription.get('text', '')
        logger.info("✅ Распознано: %r", recognized_text[:100])
        
        # Показываем распознанный текст (студенту полезно видеть)
        bot.send_message(chat_id, f"🗣️ <i>Я услышал:</i>\n«{recognized_text}»", parse_mode="HTML")
        
        # Отправляем распознанный текст в GPT для ответа
        logger.info("🤖 [7/8] Запрос к GPT с распознанным текстом...")
        response_data = await_async(get_ai_response(recognized_text))
        logger.info("✅ Ответ GPT получен: %d токенов", response_data.get('total_tokens', 0))
        
        # Сохраняем статистику (считаем и транскрипцию, и ответ)
        try:
            add_request_stats(
                user.id,
                response_data.get('prompt_tokens', 0) + 50,  # +50 за транскрипцию
                response_data.get('completion_tokens', 0),
                response_data.get('total_tokens', 0) + 50
            )
        except Exception as e:
            logger.error("❌ Ошибка stats: %s", e)
        
        # Очищаем текст и отправляем ответ
        clean_text = escape_telegram_text(response_data.get('text', '❌ Не удалось сгенерировать ответ'))
        bot.send_message(chat_id, clean_text, parse_mode=None)
        logger.info("📤 [8/8] Ответ отправлен пользователю!")
        
    except Exception as e:
        logger.error("❌ Критическая ошибка: %s", e)
        import traceback
        logger.error("Traceback: %s", traceback.format_exc())
        bot.send_message(chat_id, f"😕 Ошибка обработки голоса: {e}\n\nПопробуй ещё раз или напиши текстом!", parse_mode=None)


# ========== ЗАПУСК ==========

@bot.message_handler(content_types=["photo"])
def handle_photo(message: Message) -> None:
    """Обработка скриншотов с помощью GPT-4 Vision."""
    user = message.from_user
    chat_id = message.chat.id
    
    # 🔒 Проверка доступа
    if user.id not in ALLOWED_USERS and user.id not in ADMIN_IDS:
        bot.send_message(
            chat_id,
            "❌ Доступ только для студентов группы.",
            parse_mode=None
        )
        logger.warning("⛔ Отказано в доступе: user_id=%s", user.id)
        return
    
    logger.info("📷 [1/7] Скриншот от user_id=%s", user.id)
    
    # Регистрация пользователя
    logger.info("📝 [2/7] Регистрация пользователя...")
    try:
        add_user(user.id, user.username or "", user.first_name or "")
        logger.info("✅ Пользователь зарегистрирован")
    except Exception as e:
        logger.error("❌ Ошибка add_user: %s", e)
    
    # Проверка лимитов
    logger.info("⏱️ [3/7] Проверка rate limit...")
    allowed, error_msg = check_rate_limit(user.id, max_per_day=20)
    if not allowed:
        logger.warning("⛔ Лимит превышен!")
        bot.send_message(chat_id, error_msg, parse_mode=None)
        return
    
    # ← ДОБАВЬ СЮДА ПРОВЕРКУ ТОКЕНОВ:
    allowed, error_msg = check_token_limit(user.id, max_tokens_per_day=10000)
    if not allowed:
        bot.send_message(chat_id, error_msg, parse_mode=None)
        return
       
    logger.info("✅ [5/7] Лимиты пройдены, начинаю анализ...")
    
    # Показываем "печатает..."
    bot.send_chat_action(chat_id, "typing")
    bot.send_message(chat_id, "🔍 Анализирую скриншот...", parse_mode=None)
    
    try:
        # Скачиваем последнее фото (наивысшее качество)
        logger.info("📥 [6/7] Загрузка фото из Telegram...")
        file_info = bot.get_file(message.photo[-1].file_id)
        file_data = bot.download_file(file_info.file_path)
        logger.info("✅ Фото загружено: %d байт", len(file_data))
        
        # Анализируем через GPT-4o
        logger.info("🤖 [7/7] Отправка в GPT-4o Vision...")
        response_data = asyncio.run(analyze_image(file_data, "Что на этом скриншоте? Объясни ошибку и как исправить."))
        logger.info("✅ Анализ завершён: %d токенов", response_data.get('total_tokens', 0))
        
        # Сохраняем статистику
        try:
            add_request_stats(
                user.id,
                response_data.get('prompt_tokens', 0),
                response_data.get('completion_tokens', 0),
                response_data.get('total_tokens', 0)
            )
        except Exception as e:
            logger.error("❌ Ошибка stats: %s", e)
        
        # Очищаем текст и отправляем
        clean_text = escape_telegram_text(response_data.get('text', '❌ Не удалось проанализировать'))
        bot.send_message(chat_id, clean_text, parse_mode=None)
        logger.info("📤 Ответ отправлен пользователю!")
        
    except Exception as e:
        logger.error("❌ Критическая ошибка: %s", e)
        import traceback
        logger.error("Traceback: %s", traceback.format_exc())
        bot.send_message(chat_id, f"😕 Ошибка: {e}\n\nПопробуй отправить ещё раз!", parse_mode=None)

if __name__ == "__main__":
    logger.info("🚀 NoPainNoGane запущен!")
    bot.infinity_polling(
    timeout=90,              # ждать ответ до 90 сек
    long_polling_timeout=90  # макс. время для long polling (разрешено Телеграмом)
)
# ========== ЗАПУСК ==========
