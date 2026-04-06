import base64
import requests
from typing import Optional, Dict
from config import OPENROUTER_API_KEY, OPENROUTER_URL
from logger import logger

class ImageProcessor:
    """Обработка изображений/скриншотов (Vision)"""
    
    def __init__(self):
        self.api_key = OPENROUTER_API_KEY
        self.api_url = OPENROUTER_URL
        # Используем Qwen-VL для анализа изображений
        self.vision_model = "qwen/qwen-2-vl-72b-instruct"
    
    async def analyze_image(self, image_url: str, caption: str = "") -> Optional[str]:
        """
        Анализ скриншота/изображения
        
        Args:
            image_url: URL изображения от Telegram
            caption: Текстовое пояснение от пользователя
        
        Returns:
            Описание изображения + рекомендации
        """
        try:
            # Скачиваем изображение
            image_data = await self._download_image(image_url)
            if not image_data:
                return None
            
            # Кодируем в base64
            base64_image = base64.b64encode(image_data).decode('utf-8')
            
            # Отправляем в Vision-модель
            analysis = await self._analyze_with_vision(base64_image, caption)
            
            if analysis:
                logger.info(f"Изображение проанализировано: {analysis[:50]}...")
                return analysis
            else:
                return None
        
        except Exception as e:
            logger.error(f"Ошибка анализа изображения: {e}")
            return None
    
    async def _download_image(self, url: str) -> Optional[bytes]:
        """Скачивание изображения"""
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            return response.content
        except Exception as e:
            logger.error(f"Ошибка скачивания изображения: {e}")
            return None
    
    async def _analyze_with_vision(self, base64_image: str, caption: str) -> Optional[str]:
        """Анализ через Qwen-VL"""
        
        # Системный промпт для анализа скриншотов
        system_prompt = """Ты — ассистент учебного отдела академии. 
Анализируй скриншоты от студентов:
1. Определи, что изображено (Platonus, ошибка, расписание, оценки и т.д.)
2. Выяви проблему (если есть)
3. Дай конкретную рекомендацию по решению
4. Ссылайся на Platonus, если применимо
5. Отвечай кратко, по делу, на русском языке"""

        # Формируем запрос
        user_content = []
        
        # Добавляем изображение
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{base64_image}"
            }
        })
        
        # Добавляем текст
        text_prompt = f"Что на этом скриншоте? {caption if caption else 'Опиши, что видишь и дай рекомендацию.'}"
        user_content.append({
            "type": "text",
            "text": text_prompt
        })
        
        payload = {
            "model": self.vision_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "max_tokens": 500,
            "temperature": 0.3
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://academic-bot.local",
            "X-Title": "Academic Bot Vision"
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            result = response.json()
            analysis = result['choices'][0]['message']['content'].strip()
            
            return analysis
        
        except requests.exceptions.Timeout:
            logger.error("Таймаут Vision API")
            return self._fallback_analysis()
        
        except Exception as e:
            logger.error(f"Vision API ошибка: {e}")
            return self._fallback_analysis()
    
    def _fallback_analysis(self) -> str:
        """Заглушка, если Vision недоступен"""
        return (
            "📸 Вижу изображение, но не могу его проанализировать.\n\n"
            "Пожалуйста, опишите текстом:\n"
            "• Что именно не работает?\n"
            "• Какую ошибку вы видите?\n"
            "• Что вы пытались сделать?\n\n"
            "Или отправьте скриншот повторно через 1-2 минуты."
        )