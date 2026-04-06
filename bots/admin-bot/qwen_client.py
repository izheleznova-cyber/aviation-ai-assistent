import requests
import json
from typing import Optional
from config import OPENROUTER_API_KEY, OPENROUTER_MODEL, OPENROUTER_URL, REQUEST_TIMEOUT
from logger import logger

class QwenClient:
    """Клиент для работы с Qwen через OpenRouter"""
    
    def __init__(self):
        self.headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://academic-bot.local",
            "X-Title": "Academic Department Bot"
        }
    
    def get_response(self, question: str, context: dict = None, 
                     language: str = 'ru', max_tokens: int = 500) -> Optional[str]:
        """
        Получение ответа от Qwen
        
        Args:
            question: Вопрос пользователя
            context: Контекст (категория, сущности)
            language: Язык ответа (ru/kz/en)
            max_tokens: Максимальная длина ответа
        
        Returns:
            Ответ от модели или None при ошибке
        """
        
        # Системный промпт
        system_prompt = self._get_system_prompt(language)
        
        # Формирование сообщения
        user_message = self._format_user_message(question, context, language)
        
        payload = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            "max_tokens": max_tokens,
            "temperature": 0.3,  # Более точные ответы
            "top_p": 0.9
        }
        
        try:
            response = requests.post(
                OPENROUTER_URL,
                headers=self.headers,
                json=payload,
                timeout=REQUEST_TIMEOUT
            )
            response.raise_for_status()
            
            result = response.json()
            answer = result['choices'][0]['message']['content'].strip()
            
            logger.info(f"Qwen ответ получен (tokens: {result.get('usage', {}).get('total_tokens', 'N/A')})")
            return answer
        
        except requests.exceptions.Timeout:
            logger.error("Таймаут при запросе к Qwen")
            return self._get_fallback_response(language, "timeout")
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка запроса к Qwen: {e}")
            return self._get_fallback_response(language, "network_error")
        
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            logger.error(f"Ошибка парсинга ответа Qwen: {e}")
            return self._get_fallback_response(language, "parse_error")
    
    def _get_system_prompt(self, language: str) -> str:
        """Системный промпт в зависимости от языка"""
        prompts = {
            'ru': """Ты — ассистент учебного отдела Академии гражданской авиации (Алматы, Казахстан).
Отвечай кратко, по делу, на русском языке. Используй эмодзи для наглядности.
Если не знаешь ответа — честно скажи об этом и предложи обратиться в учебный отдел.
Всегда ссылайся на Platonus, если это возможно.""",
            
            'kz': """Сіз авиация академиясының оқу бөлімінің көмекшісісіз (Алматы, Қазақстан).
Қысқа әрі нақты жауап беріңіз. Platonus жүйесіне сілтеме жасаңыз.
Егер жауапты білмесеңіз — оқу бөліміне хабарласуды ұсыныңыз.""",
            
            'en': """You are an assistant of the Academic Department of Civil Aviation Academy (Almaty, Kazakhstan).
Answer briefly and to the point in English. Reference Platonus system when possible.
If you don't know the answer, suggest contacting the academic office."""
        }
        
        return prompts.get(language, prompts['ru'])
    
    def _format_user_message(self, question: str, context: dict, language: str) -> str:
        """Форматирование сообщения пользователя с контекстом"""
        context_str = ""
        
        if context:
            if context.get('category'):
                context_str += f"Категория: {context['category']}\n"
            if context.get('entities'):
                context_str += f"Сущности: {context['entities']}\n"
            if context.get('urgency') == 'high':
                context_str += "⚠️ СРОЧНЫЙ ВОПРОС\n"
        
        return f"{context_str}\nВопрос: {question}"
    
    def _get_fallback_response(self, language: str, error_type: str) -> str:
        """Резервный ответ при ошибке"""
        fallbacks = {
            'ru': {
                'timeout': "⏳ Сервис временно недоступен. Попробуйте через минуту или напишите в учебный отдел.",
                'network_error': "🌐 Ошибка соединения. Проверьте интернет или обратитесь: study@agakaz.kz",
                'parse_error': "⚠️ Неверный формат ответа. Попробуйте переформулировать вопрос."
            },
            'kz': {
                'timeout': "⏳ Қызмет уақытша қолжетімсіз. Бір минуттан кейін қайта көріңіз.",
                'network_error': "🌐 Байланыс қатесі. study@agakaz.kz поштасына жазыңыз.",
                'parse_error': "⚠️ Жауап форматы қате. Сұрақты қайта тұжырымдаңыз."
            },
            'en': {
                'timeout': "⏳ Service temporarily unavailable. Try again in a minute.",
                'network_error': "🌐 Connection error. Contact: study@agakaz.kz",
                'parse_error': "⚠️ Invalid response format. Try rephrasing your question."
            }
        }
        
        return fallbacks.get(language, fallbacks['ru']).get(error_type, fallbacks['ru']['network_error'])
    def _get_system_prompt(self, language: str) -> str:
        """Системный промпт в зависимости от языка"""
        prompts = {
            'ru': """Ты — ассистент учебного отдела Академии гражданской авиации (Алматы, Казахстан).
    Отвечай кратко, по делу, на русском языке. Используй эмодзи для наглядности.
    Если не знаешь ответа — честно скажи об этом и предложи обратиться в учебный отдел.
    Всегда ссылайся на Platonus, если это возможно.
    Поддерживай дружелюбный, но профессиональный тон.""",
        
        'kz': """Сіз Алматыдағы Азаматтық авиация академиясының оқу бөлімінің көмекшісісіз.
    Қысқа әрі нақты жауап беріңіз, қазақ тілінде. Көрнекілік үшін эмодзи қолданыңыз.
    Егер жауапты білмесеңіз — шынайы айтып, оқу бөліміне хабарласуды ұсыныңыз.
    Мүмкін болса, әрқашан Platonus жүйесіне сілтеме жасаңыз.
    Достық, бірақ кәсіби тонды сақтаңыз.""",
        
        'en': """You are an assistant of the Academic Department of Civil Aviation Academy (Almaty, Kazakhstan).
    Answer briefly and to the point in English. Reference Platonus system when possible.
    If you don't know the answer, suggest contacting the academic office.
    Maintain a friendly but professional tone."""
        }
    
        return prompts.get(language, prompts['ru'])

# Глобальный клиент
qwen_client = QwenClient()