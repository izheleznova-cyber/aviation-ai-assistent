import re
from typing import Dict, List, Optional
from synonyms import TYPO_FIXES, SYNONYMS, CATEGORIES
from logger import logger
from typing import Dict, List, Optional


class NLPProcessor:
    """Обработчик естественного языка"""
    
    @staticmethod
    def detect_language(text: str) -> str:
        """Определение языка вопроса"""
        text_lower = text.lower()
        
        # Казахский (кириллица с национальными буквами)
        if any(c in text_lower for c in 'әіңғұүқөһӘІҢҒҰҮҚӨҺ'):
            return 'kz'
        
        # Английский (простые эвристики)
        english_patterns = [
            r'\b(how|what|when|where|why|who|help|schedule|deadline)\b'
        ]
        if any(re.search(p, text_lower, re.I) for p in english_patterns):
            return 'en'
        
        # По умолчанию — русский
        return 'ru'
    
    @staticmethod
    def normalize_question(question: str) -> str:
        """Нормализация вопроса: исправление опечаток, очистка"""
        # Исправление опечаток
        normalized = question.lower()
        for typo, correct in TYPO_FIXES.items():
            normalized = normalized.replace(typo, correct)
        
        # Удаление лишних пробелов и знаков препинания
        normalized = ' '.join(normalized.split())
        normalized = re.sub(r'[^\w\sа-яёa-z]', '', normalized)
        
        return normalized.strip()
    
    @staticmethod
    def expand_with_synonyms(question: str) -> List[str]:
        """Генерация альтернативных формулировок через синонимы"""
        variants = {question}
        words = question.lower().split()
        
        for word in words:
            for key, synonyms in SYNONYMS.items():
                if word == key or word in synonyms:
                    # Заменяем слово на все синонимы
                    for synonym in synonyms + [key]:
                        variant = question.lower().replace(word, synonym)
                        variants.add(variant)
        
        return list(variants)[:10]  # Максимум 10 вариантов
    
    @staticmethod
    def extract_context(question: str) -> Dict:
        """Извлечение контекста: категория, сущности, срочность, тон"""
        context = {
            'category': None,
            'entities': {},
            'urgency': 'normal',
            'tone': 'neutral'
        }
        
        q_lower = question.lower()
        
        # Определение категории
        for category, keywords in CATEGORIES.items():
            if any(kw in q_lower for kw in keywords):
                context['category'] = category
                break
        
        # Извлечение сущностей (простая эвристика)
        # Номера групп
        group_match = re.search(r'(группа\s+)?(\d{3,4})', q_lower)
        if group_match:
            context['entities']['group'] = group_match.group(2)
        
        # Предметы (по ключевым словам)
        subjects = ['питон', 'python', 'бпла', 'физика', 'математика', 'английский']
        for subject in subjects:
            if subject in q_lower:
                context['entities']['subject'] = subject
                break
        
        # Срочность
        urgent_words = ['срочно', 'завтра', 'сегодня', 'помогите', 'горю', 'не работает']
        if any(word in q_lower for word in urgent_words):
            context['urgency'] = 'high'
        
        # Эмоциональный тон
        negative_words = ['не работает', 'ошибка', 'проблема', 'не могу', 'помогите']
        if any(word in q_lower for word in negative_words):
            context['tone'] = 'frustrated'
        
        return context
    
    @staticmethod
    def generate_clarification_question(context: Dict, attempt: int) -> str:
        """Генерация уточняющего вопроса"""
        clarifications = {
            'расписание': [
                "Вы имеете в виду расписание на текущую неделю или на всю сессию?",
                "Уточните: расписание занятий или график экзаменов?",
                "Для какой группы нужно расписание? (напишите номер)"
            ],
            'дедлайны': [
                "По какому предмету вас интересуют дедлайны?",
                "Вы спрашиваете про лабораторную, курсовую или тест?",
                "Нужен общий список дедлайнов или по конкретному заданию?"
            ],
            'экзамены': [
                "Вас интересует расписание экзаменов или билеты для подготовки?",
                "Вопрос по основной сессии или пересдачам?",
                "Уточните предмет или специальность"
            ],
            'справки': [
                "Какая именно справка вам нужна? (об обучении, успеваемости, для визы)",
                "Вам нужна электронная справка или бумажная с печатью?",
                "Справка для себя или для третьей стороны (работодатель, виза)?"
            ],
            'заявления': [
                "Какое заявление вы хотите подать? (академический отпуск, перевод, пересдача)",
                "Уточните тип заявления или цель",
                "Заявление на имя кого? (декан, зав. кафедрой, ректор)"
            ]
        }
        
        category = context.get('category')
        if category and category in clarifications:
            options = clarifications[category]
            return options[min(attempt - 1, len(options) - 1)]
        
        # Универсальный уточняющий вопрос
        universal_questions = [
            "❓ Уточните, пожалуйста, ваш вопрос — я постараюсь помочь точнее.",
            "❓ Не совсем понял. Можете переформулировать или привести пример?",
            "❓ Попробуйте описать проблему подробнее: что именно нужно узнать?"
        ]

# Расширенный словарь опечаток (добавляем казахские)
TYPO_FIXES = {
    # Русские опечатки (уже были)
    "распсание": "расписание", "раписание": "расписание",
    "дедлан": "дедлайн", "екзамен": "экзамен",
    # Казахские опечатки
    "кесте": "кесте", "кестесі": "кесте",  # нормализация
    "мерзім": "дедлайн", "мерзімі": "дедлайн",
    "емтихан": "экзамен", "емтиханы": "экзамен",
    "анықтама": "справка", "анықтамасы": "справка",
    "өтініш": "заявление", "өтініші": "заявление",
    "платонус": "Platonus", "платон": "Platonus"
}

# Синонимы для русского языка
SYNONYMS_RU = {
    "расписание": ["распис", "график", "пары", "занятия", "урок", "лекция"],
    "дедлайн": ["срок", "время сдачи", "когда сдать", "крайний срок"],
    "экзамен": ["сессия", "экзаменовка", "тест", "контрольная", "зачёт"],
    "справка": ["документ", "подтверждение", "выписка", "бумага"],
    "заявление": ["просьба", "обращение", "ходатайство", "запрос"],
    "Platonus": ["платонус", "платон", "система", "портал", "личный кабинет"],
    "учебный отдел": ["деканат", "учебка", "методист", "учебная часть"],
    "БПЛА": ["дрон", "беспилотник", "квадрокоптер", "UAV"],
}

# Синонимы для казахского языка
SYNONYMS_KZ = {
    "кесте": ["расписание", "график", "сабақ", "дәріс", "паралар"],
    "дедлайн": ["мерзім", "тапсыру уақыты", "соңғы мерзім", "уақыт"],
    "экзамен": ["емтихан", "сессия", "тест", "бақылау", "зачет"],
    "справка": ["анықтама", "құжат", "растайтын қағаз", "выписка"],
    "заявление": ["өтініш", "арыз", "сұраныс", "хабарлама"],
    "Platonus": ["платонус", "жүйе", "портал", "студент кабинеті"],
    "оқу бөлімі": ["деканат", "оқу ісі", "әдіскер", "оқу бөлімі"],
    "БПЛА": ["дрон", "ұшқышсыз ұшақ", "квадрокоптер", "БПЛА"],
}

# Категории вопросов (двуязычные ключевые слова)
CATEGORIES = {
    "расписание": {
        'ru': ["распис", "график", "пары", "занятия", "урок"],
        'kz': ["кесте", "сабақ", "дәріс", "паралар", "график"]
    },
    "дедлайны": {
        'ru': ["дедлайн", "срок", "сдать", "время сдачи"],
        'kz': ["мерзім", "тапсыру", "уақыт", "соңғы күн"]
    },
    "экзамены": {
        'ru': ["экзамен", "сессия", "билет", "пересдача"],
        'kz': ["емтихан", "сессия", "билет", "қайта тапсыру"]
    },
    "справки": {
        'ru': ["справка", "документ", "подтверждение"],
        'kz': ["анықтама", "құжат", "растау"]
    },
    "заявления": {
        'ru': ["заявление", "отпуск", "перевод", "восстановление"],
        'kz': ["өтініш", "деміліс", "ауысу", "қалпына келтіру"]
    },
    "контакты": {
        'ru': ["контакт", "телефон", "email", "куда обратиться"],
        'kz': ["байланыс", "телефон", "пошта", "кімге хабарласу"]
    },
    "навигация": {
        'ru': ["корпус", "кабинет", "аудитория", "где находится"],
        'kz': ["корпус", "кабинет", "аудитория", "қайда орналасқан"]
    },
    "авиационная_специфика": {
        'ru': ["бпла", "лётная", "аэродром", "симулятор", "ICAO"],
        'kz': ["бпла", "ұшу", "аэродром", "симулятор", "ICAO"]
    }
}


class NLPProcessor:
    """Обработчик естественного языка (двуязычный)"""
    
    @staticmethod
    def detect_language(text: str) -> str:
        """
        Определение языка: ru / kz / en
        Приоритет: явные маркеры → статистика → дефолт
        """
        if not text:
            return DEFAULT_LANGUAGE
        
        text_lower = text.lower()
        
        # 🇰🇿 Казахские маркеры (уникальные буквы и слова)
        kz_cyrillic_chars = set('әіңғұүқөһӘІҢҒҰҮҚӨҺ')
        kz_words = [
            'сәлем', 'қайда', 'қалай', 'қашан', 'кім', 'неге', 'не',
            'кесте', 'емтихан', 'анықтама', 'өтініш', 'мерзім',
            'оқу', 'бөлімі', 'студент', 'топ', 'сабақ', 'дәріс',
            'ұшу', 'аэродром', 'дрон', 'бпла'
        ]
        
        # 🇷🇺 Русские маркеры (частые слова)
        ru_words = [
            'привет', 'здравствуйте', 'где', 'как', 'когда', 'что', 'кто',
            'расписание', 'дедлайн', 'экзамен', 'справка', 'заявление',
            'учебный', 'отдел', 'студент', 'группа', 'пара', 'лекция'
        ]
        
        # 🇬🇧 Английские маркеры
        en_words = ['hello', 'hi', 'where', 'how', 'when', 'what', 'schedule', 'deadline']
        
        # Подсчёт маркеров
        kz_score = sum(1 for c in text_lower if c in kz_cyrillic_chars)
        kz_score += sum(1 for word in kz_words if word in text_lower)
        
        ru_score = sum(1 for word in ru_words if word in text_lower)
        en_score = sum(1 for word in en_words if word in text_lower)
        
        # Определение по максимальному счёту
        scores = {'kz': kz_score, 'ru': ru_score, 'en': en_score}
        detected = max(scores, key=scores.get)
        
        # Если все нули — дефолтный язык
        if scores[detected] == 0:
            return DEFAULT_LANGUAGE
        
        return detected
    
    @staticmethod
    def normalize_question(question: str, language: str = None) -> str:
        """Нормализация вопроса с учётом языка"""
        if language is None:
            language = NLPProcessor.detect_language(question)
        
        # Исправление опечаток (общие + языковые)
        normalized = question.lower()
        for typo, correct in TYPO_FIXES.items():
            normalized = normalized.replace(typo, correct)
        
        # Удаление лишних пробелов и знаков препинания
        normalized = ' '.join(normalized.split())
        normalized = re.sub(r'[^\w\sа-яёa-zәіңғұүқөһ]', '', normalized, flags=re.IGNORECASE)
        
        return normalized.strip()
    
    @staticmethod
    def expand_with_synonyms(question: str, language: str = None) -> List[str]:
        """Генерация альтернативных формулировок через синонимы"""
        if language is None:
            language = NLPProcessor.detect_language(question)
        
        # Выбираем словарь синонимов по языку
        synonyms_dict = SYNONYMS_KZ if language == 'kz' else SYNONYMS_RU
        
        variants = {question.lower()}
        words = question.lower().split()
        
        for word in words:
            for key, synonyms in synonyms_dict.items():
                if word == key or word in synonyms:
                    # Заменяем слово на все синонимы
                    for synonym in synonyms + [key]:
                        variant = question.lower().replace(word, synonym)
                        variants.add(variant)
        
        return list(variants)[:15]  # Максимум 15 вариантов
    
    @staticmethod
    def extract_context(question: str, language: str = None) -> Dict:
        """Извлечение контекста с учётом языка"""
        if language is None:
            language = NLPProcessor.detect_language(question)
        
        context = {
            'category': None,
            'entities': {},
            'urgency': 'normal',
            'tone': 'neutral',
            'language': language
        }
        
        q_lower = question.lower()
        
        # Определение категории (двуязычный поиск)
        for category, keywords in CATEGORIES.items():
            lang_keywords = keywords.get(language, keywords.get('ru', []))
            if any(kw in q_lower for kw in lang_keywords):
                context['category'] = category
                break
        
        # Извлечение сущностей (группы, предметы)
        # Номера групп (общие для обоих языков)
        group_match = re.search(r'(группа|топ|тобы)?\s*(\d{3,4})', q_lower)
        if group_match:
            context['entities']['group'] = group_match.group(2)
        
        # Предметы (двуязычные)
        subjects = {
            'ru': ['питон', 'python', 'бпла', 'физика', 'математика', 'английский'],
            'kz': ['питон', 'python', 'бпла', 'физика', 'математика', 'ағылшын']
        }
        for subject in subjects.get(language, subjects['ru']):
            if subject in q_lower:
                context['entities']['subject'] = subject
                break
        
        # Срочность (двуязычные маркеры)
        urgent_words = {
            'ru': ['срочно', 'завтра', 'сегодня', 'помогите', 'горю', 'не работает'],
            'kz': ['шұғыл', 'ертең', 'бүгін', 'көмек', 'жұмыс істемейді']
        }
        if any(word in q_lower for word in urgent_words.get(language, [])):
            context['urgency'] = 'high'
        
        # Эмоциональный тон
        negative_words = {
            'ru': ['не работает', 'ошибка', 'проблема', 'не могу', 'помогите'],
            'kz': ['жұмыс істемейді', 'қате', 'мәселе', 'істей алмаймын', 'көмек']
        }
        if any(word in q_lower for word in negative_words.get(language, [])):
            context['tone'] = 'frustrated'
        
        return context
    
    @staticmethod
    def generate_clarification_question(context: Dict, attempt: int, language: str = 'ru') -> str:
        """Генерация уточняющего вопроса на нужном языке"""
        
        clarifications = {
            'расписание': {
                'ru': [
                    "Вы имеете в виду расписание на текущую неделю или на всю сессию?",
                    "Уточните: расписание занятий или график экзаменов?",
                    "Для какой группы нужно расписание? (напишите номер)"
                ],
                'kz': [
                    "Сіз ағымдағы аптаның кестесін немесе сессия кестесін меңзейсіз бе?",
                    "Нақтылаңыз: сабақ кестесі немесе емтихан графигі?",
                    "Қай топтың кестесі керек? (номерін жазыңыз)"
                ]
            },
            'дедлайны': {
                'ru': [
                    "По какому предмету вас интересуют дедлайны?",
                    "Вы спрашиваете про лабораторную, курсовую или тест?",
                    "Нужен общий список дедлайнов или по конкретному заданию?"
                ],
                'kz': [
                    "Қай пән бойынша мерзімдер қызықтырады?",
                    "Зертханалық жұмыс, курстық немесе тест туралы сұрайсыз ба?",
                    "Жалпы мерзімдер тізімі немесе нақты тапсырма бойынша ма?"
                ]
            },
            'экзамены': {
                'ru': [
                    "Вас интересует расписание экзаменов или билеты для подготовки?",
                    "Вопрос по основной сессии или пересдачам?",
                    "Уточните предмет или специальность"
                ],
                'kz': [
                    "Емтихан кестесі немесе дайындық билеттері қызықтыра ма?",
                    "Негізгі сессия немесе қайта тапсыру туралы ма?",
                    "Пән немесе мамандықты нақтылаңыз"
                ]
            },
            'справки': {
                'ru': [
                    "Какая именно справка вам нужна? (об обучении, успеваемости, для визы)",
                    "Вам нужна электронная справка или бумажная с печатью?",
                    "Справка для себя или для третьей стороны (работодатель, виза)?"
                ],
                'kz': [
                    "Қандай анықтама керек? (оқу туралы, үлгерім, виза үшін)",
                    "Электронды анықтама немесе мөрі бар қағаз нұсқасы ма?",
                    "Өзіңіз үшін немесе үшінші тарап үшін (жұмыс беруші, виза)?"
                ]
            }
        }
        
        category = context.get('category')
        
        if category and category in clarifications:
            options = clarifications[category].get(language, clarifications[category]['ru'])
            return options[min(attempt - 1, len(options) - 1)]
        
        # Универсальные уточняющие вопросы
        universal = {
            'ru': [
                "❓ Уточните, пожалуйста, ваш вопрос — я постараюсь помочь точнее.",
                "❓ Не совсем понял. Можете переформулировать или привести пример?",
                "❓ Попробуйте описать проблему подробнее: что именно нужно узнать?"
            ],
            'kz': [
                "❓ Сұрағыңызды нақтылаңызшы — мен дәлірек көмектесуге тырысамын.",
                "❓ Түсіне алмадым. Қайта тұжырымдап немесе мысал келтіре аласыз ба?",
                "❓ Мәселені толығырақ сипаттаңыз: нақты не білгіңіз келеді?"
            ]
        }
        
        options = universal.get(language, universal['ru'])
        return options[min(attempt - 1, len(options) - 1)]
    
    @staticmethod
    def format_response(answer: str, language: str = 'ru', context: Dict = None) -> str:
        """Форматирование ответа с эмодзи и структурой"""
        
        # Эмодзи по категории (двуязычные)
        category_emojis = {
            'расписание': {'ru': '📅', 'kz': '📅'},
            'дедлайны': {'ru': '⏰', 'kz': '⏰'},
            'экзамены': {'ru': '🎓', 'kz': '🎓'},
            'справки': {'ru': '🧾', 'kz': '🧾'},
            'заявления': {'ru': '📝', 'kz': '📝'},
            'контакты': {'ru': '📞', 'kz': '📞'},
            'навигация': {'ru': '🗺️', 'kz': '🗺️'},
            'авиационная_специфика': {'ru': '✈️', 'kz': '✈️'},
            'общий': {'ru': '💬', 'kz': '💬'}
        }
        
        category = context.get('category', 'общий') if context else 'общий'
        emoji = category_emojis.get(category, category_emojis['общий']).get(language, '💬')
        
        # Добавляем эмодзи в начало, если его ещё нет
        if not answer.startswith(emoji):
            answer = f"{emoji} {answer}"
        
        return answer       


        return universal_questions[min(attempt - 1, len(universal_questions) - 1)]