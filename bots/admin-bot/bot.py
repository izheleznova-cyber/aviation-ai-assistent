# bot.py — Исправленная версия
import asyncio
import os
import time
from datetime import datetime, timedelta
from telegram import Update, constants
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters
)

from config import (
    BOT_TOKEN, 
    READ_TIMEOUT, 
    MAX_CLARIFICATIONS, 
    STUDY_OFFICE_EMAIL,
    LANG_MESSAGES,
    DEFAULT_LANGUAGE,
    EXPORT_PATH  # ← Убедитесь, что эта константа есть в config.py
)
from knowledge import KnowledgeBase
from nlp_processor import NLPProcessor
from qwen_client import qwen_client
from voice_processor import VoiceProcessor
from image_processor import ImageProcessor
from logger import logger, log_user_interaction, log_error
from dotenv import load_dotenv
from database import BotDatabase

load_dotenv()

# Проверка API-ключей
whisper_key = os.getenv('WHISPER_API_KEY')
print(f"🔑 Whisper API Key: {whisper_key[:20]}..." if whisper_key else "❌ WHISPER_API_KEY не найден!")

# Инициализация компонентов
kb = KnowledgeBase()
nlp = NLPProcessor()
voice_processor = VoiceProcessor(
    whisper_api_url=os.getenv('WHISPER_API_URL'),
    whisper_api_key=os.getenv('WHISPER_API_KEY')
)
image_processor = ImageProcessor()
db = BotDatabase()

# Хранение состояния диалогов: user_id -> {clarification_count, context, language}
user_sessions = {}


# =============================================================================
# КОМАНДЫ БОТА
# =============================================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user_id = update.effective_user.id
    username = update.effective_user.username or f"user_{user_id}"
    
    text = update.message.text or ""
    language = nlp.detect_language(text)
    
    user_sessions[user_id] = {
        'clarification_count': 0,
        'context': None,
        'language': language
    }
    
    greetings = {
        'ru': (
            "👋 *Привет! Я ассистент учебного отдела.*\n\n"
            "📚 Могу помочь с:\n"
            "• Расписанием и дедлайнами 📅⏰\n"
            "• Экзаменами и сессией 🎓\n"
            "• Справками и заявлениями 🧾\n"
            "• Навигацией по академии 🗺️\n\n"
            "💬 *Задайте вопрос* или используйте команды:\n"
            "/help — справка\n"
            "/contacts — контакты\n"
            "/platonus — ссылки на систему\n"
            "/lang — сменить язык 🇷🇺/🇰🇿"
        ),
        'kz': (
            "👋 *Сәлем! Мен оқу бөлімінің көмекшісімін.*\n\n"
            "📚 Көмектесе аламын:\n"
            "• Кесте және мерзімдер 📅⏰\n"
            "• Емтихандар және сессия 🎓\n"
            "• Анықтамалар және өтініштер 🧾📝\n"
            "• Академия бойынша навигация 🗺️✈️\n\n"
            "💬 *Сұрағыңызды жазыңыз* немесе командалар:\n"
            "/help — анықтама\n"
            "/contacts — байланыстар\n"
            "/platonus — жүйеге сілтемелер\n"
            "/lang — тілді өзгерту 🇰🇿/🇷🇺"
        )
    }
    
    greeting_text = greetings.get(language, greetings['ru'])
    
    await update.message.reply_text(
        greeting_text,
        parse_mode=constants.ParseMode.MARKDOWN
    )
    
    log_user_interaction(
        user_id=user_id,
        username=username,
        input_type='text',
        question='/start',
        result='greeting_sent',
        language=language
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    user_id = update.effective_user.id
    language = user_sessions.get(user_id, {}).get('language', DEFAULT_LANGUAGE)
    
    help_texts = {
        'ru': (
            "📖 *Как пользоваться ботом:*\n\n"
            "1️⃣ *Задайте вопрос* текстом (например: «Где расписание?»)\n"
            "2️⃣ *Отправьте голосовое* — я распознаю и отвечу\n"
            "3️⃣ *Пришлите скриншот* с пояснением — проанализирую\n\n"
            "*Примеры вопросов:*\n"
            "• Когда дедлайн по курсовой?\n"
            "• Где посмотреть оценки?\n"
            "• Как заказать справку?\n"
            "• Куда идти за расписанием?\n\n"
            "⚠️ *Важно:*\n"
            "• Я отвечу из базы знаний или через ИИ\n"
            "• Если не пойму — задам уточняющий вопрос (макс. 3 раза)\n"
            "• После 3 уточнений — перенаправлю в учебный отдел"
        ),
        'kz': (
            "📖 *Ботты қалай пайдалану:*\n\n"
            "1️⃣ *Сұрақ жазыңыз* (мысалы: «Кесте қайда?»)\n"
            "2️⃣ *Дауысты жіберіңіз* — танымдаймын\n"
            "3️⃣ *Скриншот жіберіңіз* — талдаймын\n\n"
            "⚠️ *Маңызды:*\n"
            "• Базадан немесе ИИ арқылы жауап беремін\n"
            "• Түсінбесем — нақтылаушы сұрақ қоямын (макс. 3 рет)"
        )
    }
    
    await update.message.reply_text(
        help_texts.get(language, help_texts['ru']),
        parse_mode=constants.ParseMode.MARKDOWN
    )


async def contacts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /contacts"""
    user_id = update.effective_user.id
    language = user_sessions.get(user_id, {}).get('language', DEFAULT_LANGUAGE)
    
    contacts_texts = {
        'ru': (
            f"📞 *Контакты учебного отдела:*\n\n"
            f"📧 Email: {STUDY_OFFICE_EMAIL}\n"
            "📍 Адрес: Корпус А, кабинет 205\n"
            "🕒 Часы работы: Пн–Пт, 9:00–18:00\n"
            "           Перерыв: 13:00–14:00\n\n"
            "*Экстренно:*\n"
            "• Деканат: +7 (XXX) XXX-XX-XX\n"
            "• ИТ-поддержка Platonus: support@platonus.kz"
        ),
        'kz': (
            f"📞 *Оқу бөлімінің байланыстары:*\n\n"
            f"📧 Email: {STUDY_OFFICE_EMAIL}\n"
            "📍 Мекенжай: А ғимараты, 205 кабинет\n"
            "🕒 Жұмыс уақыты: Дұ–Жм, 9:00–18:00"
        )
    }
    
    await update.message.reply_text(
        contacts_texts.get(language, contacts_texts['ru']),
        parse_mode=constants.ParseMode.MARKDOWN
    )


async def platonus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /platonus"""
    user_id = update.effective_user.id
    language = user_sessions.get(user_id, {}).get('language', DEFAULT_LANGUAGE)
    
    platonus_texts = {
        'ru': (
            "🌐 *Ссылки на Platonus:*\n\n"
            "🔹 Веб-версия: https://platonus.[academy].kz\n"
            "🔹 Мобильное приложение:\n"
            "   • iOS: App Store → «Platonus Mobile»\n"
            "   • Android: Google Play → «Platonus Mobile»\n\n"
            "*Быстрый доступ:*\n"
            "• Расписание: Platonus → Расписание\n"
            "• Оценки: Platonus → Успеваемость\n"
            "• Задания: Platonus → Мои задания"
        ),
        'kz': (
            "🌐 *Platonus сілтемелері:*\n\n"
            "🔹 Веб-нұсқа: https://platonus.[academy].kz\n"
            "🔹 Қосымша: App Store / Google Play"
        )
    }
    
    await update.message.reply_text(
        platonus_texts.get(language, platonus_texts['ru']),
        parse_mode=constants.ParseMode.MARKDOWN
    )


async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /lang для смены языка"""
    user_id = update.effective_user.id
    
    current = user_sessions.get(user_id, {}).get('language', DEFAULT_LANGUAGE)
    new_lang = 'kz' if current == 'ru' else 'ru'
    
    if user_id not in user_sessions:
        user_sessions[user_id] = {}
    user_sessions[user_id]['language'] = new_lang
    
    messages = {
        'ru': f"🌐 Язык изменён на: 🇷🇺 Русский. Для казахского: /lang",
        'kz': f"🌐 Тіл өзгертілді: 🇰🇿 Қазақша. Орыс тілі үшін: /lang"
    }
    
    await update.message.reply_text(messages[new_lang])
    
    log_user_interaction(
        user_id=user_id,
        username=update.effective_user.username or f"user_{user_id}",
        input_type='command',
        question='/lang',
        result=f'language_switched_to_{new_lang}',
        language=new_lang
    )


# =============================================================================
# ОБРАБОТКА МЕДИА
# =============================================================================

async def handle_voice_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка голосовых сообщений"""
    user_id = update.effective_user.id
    username = update.effective_user.username or f"user_{user_id}"
    
    try:
        status_message = await update.message.reply_text("🎤 Распознаю голос...")
        
        voice = update.message.voice
        voice_file = await voice.get_file()
        
        if voice.duration and voice.duration > 300:
            await status_message.edit_text(
                "⚠️ Голосовое слишком длинное (макс. 5 мин).\n"
                "Пожалуйста, запишите короче или напишите текстом."
            )
            return
        
        text = await voice_processor.transcribe_voice(voice_file.file_path)
        
        if text and "[Голосовое сообщение" not in text:
            await status_message.edit_text(f"✅ Распознано: «{text[:50]}...»\n\n🤔 Ищу ответ...")
            await process_text_question(update, context, text, 'voice')
        else:
            await status_message.edit_text(
                "⚠️ Не удалось распознать голос.\n\n"
                "Попробуйте:\n"
                "1️⃣ Говорить громче и чётче\n"
                "2️⃣ Написать вопрос текстом\n"
                "3️⃣ Отправить скриншот с пояснением"
            )
        
        log_user_interaction(
            user_id=user_id,
            username=username,
            input_type='voice',
            question=f'[voice] {text if text else "not_transcribed"}',
            result='voice_processed' if text else 'voice_failed'
        )
    
    except Exception as e:
        logger.error(f"Ошибка обработки голоса: {e}")
        await update.message.reply_text(
            "⚠️ Ошибка обработки голосового сообщения.\n"
            "Пожалуйста, напишите вопрос текстом."
        )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка фотографий/скриншотов"""
    user_id = update.effective_user.id
    username = update.effective_user.username or f"user_{user_id}"
    caption = update.message.caption or ""
    
    try:
        status_message = await update.message.reply_text("📸 Анализирую скриншот...")
        
        photo = await update.message.photo[-1].get_file()
        analysis = await image_processor.analyze_image(photo.file_path, caption)
        
        if analysis:
            await status_message.edit_text(f"📸 Анализ скриншота:\n\n{analysis}")
            
            log_user_interaction(
                user_id=user_id,
                username=username,
                input_type='image',
                question=f'[image] {caption[:50]}',
                result='image_analyzed'
            )
        else:
            await status_message.edit_text(
                "⚠️ Не удалось проанализировать изображение.\n\n"
                "Попробуйте:\n"
                "1️⃣ Сделать скриншот чётче\n"
                "2️⃣ Обвести проблему красным/стрелкой\n"
                "3️⃣ Добавить текстовое пояснение"
            )
    
    except Exception as e:
        logger.error(f"Ошибка обработки изображения: {e}")
        await update.message.reply_text(
            "⚠️ Ошибка анализа скриншота.\n"
            "Пожалуйста, опишите проблему текстом."
        )


# =============================================================================
# ОСНОВНАЯ ЛОГИКА ОБРАБОТКИ ВОПРОСОВ
# =============================================================================

async def process_text_question(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                                 text: str, input_type: str = 'text'):
    """Универсальная обработка текстового вопроса (из текста или голоса)"""
    start_time = time.time()
    
    user_id = update.effective_user.id
    username = update.effective_user.username or f"user_{user_id}"
    
    # Инициализация сессии
    if user_id not in user_sessions:
        user_sessions[user_id] = {
            'clarification_count': 0,
            'context': None,
            'language': nlp.detect_language(text)
        }
    
    session = user_sessions[user_id]
    language = session['language']
    
    # Шаг 1: Нормализация
    normalized = nlp.normalize_question(text, language)
    
    # Шаг 2: Извлечение контекста
    context_data = nlp.extract_context(text, language)
    session['context'] = context_data
    
    # Шаг 3: Генерация вариантов с синонимами
    variants = nlp.expand_with_synonyms(normalized, language)
    
    # Шаг 4: Поиск в базе знаний
    answer = kb.search_bilingual(normalized, language, variants)
    
    answer_text = None
    qwen_answer = None
    
    if answer:
        answer_text = answer.get(f'answer_{language}', answer['answer'])
        formatted = nlp.format_response(answer_text, language, context_data)
        
        await update.message.reply_text(
            formatted,
            parse_mode=constants.ParseMode.MARKDOWN
        )
        session['clarification_count'] = 0
        
        # Логирование
        response_time_ms = int((time.time() - start_time) * 1000)
        await db.log_dialogue(
            user_id=user_id,
            question=text,
            answer=answer_text,
            input_type=input_type,
            language=language,
            category=context_data.get('category'),
            answer_source='kb',
            clarification_count=0,
            response_time_ms=response_time_ms,
            question_normalized=normalized,
            metadata={'entities': context_data.get('entities'), 'urgency': context_data.get('urgency')}
        )
        log_user_interaction(
            user_id=user_id, username=username, input_type=input_type,
            question=text, result='found_in_kb', language=language
        )
        return
    
    # Шаг 5: Проверка лимита уточнений
    if session['clarification_count'] >= MAX_CLARIFICATIONS:
        await send_fallback_message(update, language)
        session['clarification_count'] = 0
        return
    
    # Шаг 6: Запрос к Qwen
    await update.message.reply_text("🤔 Ищу ответ...")
    
    qwen_answer = qwen_client.get_response(
        question=text, context=context_data, language=language
    )
    
    if qwen_answer:
        await update.message.reply_text(qwen_answer)
        session['clarification_count'] = 0
        
        response_time_ms = int((time.time() - start_time) * 1000)
        await db.log_dialogue(
            user_id=user_id, question=text, answer=qwen_answer,
            input_type=input_type, language=language,
            category=context_data.get('category'), answer_source='qwen',
            clarification_count=0, response_time_ms=response_time_ms,
            question_normalized=normalized,
            metadata={'entities': context_data.get('entities')}
        )
        log_user_interaction(
            user_id=user_id, username=username, input_type=input_type,
            question=text, result='answered_by_qwen', language=language
        )
    else:
        session['clarification_count'] += 1
        clarification = nlp.generate_clarification_question(
            context_data, session['clarification_count'], language
        )
        await update.message.reply_text(
            f"{clarification}\n\n"
            f"_(Попытка {session['clarification_count']} из {MAX_CLARIFICATIONS})_",
            parse_mode=constants.ParseMode.MARKDOWN
        )
        log_user_interaction(
            user_id=user_id, username=username, input_type=input_type,
            question=text, result=f'clarification_{session["clarification_count"]}',
            language=language
        )


async def send_fallback_message(update: Update, language: str):
    """Отправка сообщения при исчерпании попыток уточнения"""
    fallback_messages = {
        'ru': (
            f"🙏 К сожалению, я не смог точно понять ваш вопрос.\n\n"
            f"*Рекомендую:*\n"
            f"1️⃣ Напишите в учебный отдел: {STUDY_OFFICE_EMAIL}\n"
            f"2️⃣ Укажите: [Тема] + [Группа] + [ФИО] + [Суть вопроса]\n"
            f"3️⃣ Приложите скриншот, если вопрос по системе Platonus\n\n"
            f"Или переформулируйте вопрос проще — я постараюсь помочь! 🤝"
        ),
        'kz': (
            f"🙏 Өкінішке орай, сұрағыңызды түсіне алмадым.\n\n"
            f"*Ұсыныс:*\n"
            f"1️⃣ Оқу бөліміне жазыңыз: {STUDY_OFFICE_EMAIL}\n"
            f"2️⃣ Көрсетіңіз: [Тақырып] + [Топ] + [Аты-жөні]"
        )
    }
    
    await update.message.reply_text(
        fallback_messages.get(language, fallback_messages['ru']),
        parse_mode=constants.ParseMode.MARKDOWN
    )


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений"""
    text = update.message.text.strip()
    await process_text_question(update, context, text, 'text')


# =============================================================================
# АДМИН-КОМАНДЫ
# =============================================================================

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/stats — статистика бота (только для админов)"""
    user_id = update.effective_user.id
    
    # Замените на вашу логику проверки админов
    ADMIN_IDS = [int(x) for x in os.getenv('ADMIN_IDS', '').split(',') if x.strip()]
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("🔒 Доступ только для администраторов")
        return
    
    end_date = datetime.now().isoformat()
    start_date = (datetime.now() - timedelta(days=7)).isoformat()
    
    stats = await db.get_analytics(start_date=start_date, end_date=end_date)
    
    total = sum(s['total_questions'] for s in stats)
    
    report = (
        f"📊 *Статистика за 7 дней:*\n\n"
        f"🔹 Всего вопросов: {total}\n"
        f"🔹 Источники ответов:\n"
    )
    
    for s in stats:
        report += f"   • {s['answer_source']}: {s['total_questions']}\n"
    
    await update.message.reply_text(report, parse_mode=constants.ParseMode.MARKDOWN)


async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/export — экспорт логов в CSV (только для админов)"""
    user_id = update.effective_user.id
    
    ADMIN_IDS = [int(x) for x in os.getenv('ADMIN_IDS', '').split(',') if x.strip()]
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("🔒 Доступ только для администраторов")
        return
    
    os.makedirs(EXPORT_PATH, exist_ok=True)
    filename = f"{EXPORT_PATH}logs_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    
    await update.message.reply_text("📦 Готовлю экспорт...")
    
    output = await db.export_to_csv(filename)
    
    with open(output, 'rb') as f:
        await update.message.reply_document(
            document=f,
            filename=f"bot_logs_{datetime.now().strftime('%Y%m%d')}.csv",
            caption="📊 Логи диалогов для анализа"
        )


# =============================================================================
# ОБРАБОТКА ОШИБОК
# =============================================================================

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ошибок"""
    log_error(
        error_type='telegram_error',
        error_message=str(context.error),
        context={
            'update': str(update),
            'chat_id': update.effective_chat.id if update else None
        }
    )
    
    if update and update.effective_message:
        await update.effective_message.reply_text(
            "⚠️ Произошла ошибка. Попробуйте позже или напишите в учебный отдел."
        )


# =============================================================================
# ЗАПУСК БОТА
# =============================================================================

async def init_database_only():
    """Только инициализация БД — без запуска polling"""
    await db.init()
    logger.info("✅ База данных готова")


def main():
    """Точка входа — синхронная, как требует python-telegram-bot"""
    
    # 1. Инициализируем БД в отдельном цикле (кратковременно)
    asyncio.run(init_database_only())
    
    # 2. Создаём приложение
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # 3. Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("contacts", contacts_command))
    application.add_handler(CommandHandler("platonus", platonus_command))
    application.add_handler(CommandHandler("lang", language_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("export", export_command))
    
    # Приоритет: фото > голос > текст
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.VOICE, handle_voice_message))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    # 4. Запускаем polling — он сам управляет event loop!
    logger.info("🤖 Бот запущен...")
    print("🤖 Бот запущен! Нажмите Ctrl+C для остановки")
    
    # ❗ run_polling() блокирует поток и управляет циклом внутри
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        timeout=READ_TIMEOUT
    )


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен пользователем")
    except Exception as e:
        logger.critical(f"Критическая ошибка: {e}")
        raise