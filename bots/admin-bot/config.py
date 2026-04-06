import os
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

# Telegram
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

# OpenRouter + Qwen
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')
OPENROUTER_MODEL = os.getenv('OPENROUTER_MODEL', 'qwen/qwen-2.5-72b-instruct')
OPENROUTER_URL = os.getenv('OPENROUTER_URL', 'https://openrouter.ai/api/v1/chat/completions')

# Язык по умолчанию
DEFAULT_LANGUAGE = os.getenv('DEFAULT_LANGUAGE', 'ru')

# Логирование
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_FILE = os.getenv('LOG_FILE', 'logs/bot.log')

# Таймауты
READ_TIMEOUT = 30
REQUEST_TIMEOUT = 30

# Максимум уточнений
MAX_CLARIFICATIONS = 3

# Контакты учебного отдела
STUDY_OFFICE_EMAIL = "officey@agakaz.kz"
STUDY_OFFICE_PHONE = "+7 (727) 339-99-29"
STUDY_OFFICE_LOCATION = "Корпус A, каб. 100"

# Whisper API (для голоса)
WHISPER_API_URL = os.getenv('WHISPER_API_URL', 'https://api.openai.com/v1/audio/transcriptions')
WHISPER_API_KEY = os.getenv('WHISPER_API_KEY', '')  # Опционально

# Vision настройки
VISION_MODEL = os.getenv('VISION_MODEL', 'qwen/qwen-2-vl-72b-instruct')

# Ограничения
MAX_VOICE_DURATION_SEC = 300  # Макс. длительность голоса (5 мин)
MAX_IMAGE_SIZE_MB = 10  # Макс. размер изображения

# Языковые настройки
SUPPORTED_LANGUAGES = ['ru', 'kz']
DEFAULT_LANGUAGE = 'ru'

# Сообщения на разных языках
LANG_MESSAGES = {
    'ru': {
        'welcome': "👋 *Привет! Я ассистент учебного отдела.*",
        'help': "📖 *Справка*",
        'thinking': "🤔 Ищу ответ...",
        'clarify': "❓ Уточните, пожалуйста, ваш вопрос",
        'fallback': "🙏 К сожалению, я не смог понять вопрос",
        'voice_processing': "🎤 Распознаю голос...",
        'image_processing': "📸 Анализирую скриншот...",
        'language_switch': "🌐 Язык: 🇷🇺 Русский"
    },
    'kz': {
        'welcome': "👋 *Сәлем! Мен оқу бөлімінің көмекшісімін.*",
        'help': "📖 *Анықтама*",
        'thinking': "🤔 Жауап іздеп жатырмын...",
        'clarify': "❓ Сұрағыңызды нақтылаңызшы",
        'fallback': "🙏 Өкінішке орай, сұрағыңызды түсіне алмадым",
        'voice_processing': "🎤 Дауысты танымдап жатырмын...",
        'image_processing': "📸 Суретті талдап жатырмын...",
        'language_switch': "🌐 Тіл: 🇰🇿 Қазақша"
    }
}

# База данных
DB_PATH = os.getenv('DB_PATH', 'data/bot_logs.db')
DB_TYPE = os.getenv('DB_TYPE', 'sqlite')  # sqlite / postgresql

# Логирование и приватность
LOG_PERSONAL_DATA = os.getenv('LOG_PERSONAL_DATA', 'false').lower() == 'true'
ANONYMIZE_AFTER_DAYS = int(os.getenv('ANONYMIZE_AFTER_DAYS', '90'))  # Авто-анонимизация
EXPORT_PATH = os.getenv('EXPORT_PATH', 'exports/')

# Аналитика
ANALYTICS_ENABLED = os.getenv('ANALYTICS_ENABLED', 'true').lower() == 'true'