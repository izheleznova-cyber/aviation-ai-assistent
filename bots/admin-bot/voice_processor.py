import os
import tempfile
import requests
from typing import Optional
from logger import logger

class VoiceProcessor:
    """Обработка голосовых сообщений (Speech-to-Text)"""
    
    def __init__(self, whisper_api_url: str = None, whisper_api_key: str = None):
        """
        Инициализация процессора голоса
        
        Args:
            whisper_api_url: URL API для распознавания (OpenAI/Whisper)
            whisper_api_key: API ключ
        """
        self.whisper_api_url = whisper_api_url or "https://api.openai.com/v1/audio/transcriptions"
        self.whisper_api_key = whisper_api_key
    
    async def transcribe_voice(self, voice_file_url: str, language: str = 'ru') -> Optional[str]:
        """
        Распознавание голосового сообщения
        
        Args:
            voice_file_url: URL файла от Telegram
            language: Язык распознавания (ru/kz/en)
        
        Returns:
            Распознанный текст или None при ошибке
        """
        try:
            # Скачиваем аудиофайл
            audio_data = await self._download_file(voice_file_url)
            if not audio_data:
                return None
            
            # Распознаем через Whisper API
            text = await self._transcribe_with_whisper(audio_data, language)
            
            if text:
                logger.info(f"Голос распознан: {text[:50]}...")
                return text.strip()
            else:
                return None
        
        except Exception as e:
            logger.error(f"Ошибка распознавания голоса: {e}")
            return None
    
    async def _download_file(self, url: str) -> Optional[bytes]:
        """Скачивание файла по URL"""
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            return response.content
        except Exception as e:
            logger.error(f"Ошибка скачивания файла: {e}")
            return None
    
    async def _transcribe_with_whisper(self, audio_data: bytes, language: str) -> Optional[str]:
        """Распознавание через Whisper API"""
        
        # Если нет API ключа — используем заглушку
        if not self.whisper_api_key:
            return self._fallback_transcription()
        
        try:
            # Создаём временный файл
            with tempfile.NamedTemporaryFile(suffix='.ogg', delete=False) as f:
                f.write(audio_data)
                temp_path = f.name
            
            try:
                # Отправляем в Whisper API
                with open(temp_path, 'rb') as f:
                    files = {'file': f}
                    data = {
                        'model': 'whisper-1',
                        'language': language if language in ['ru', 'en'] else 'ru'
                    }
                    headers = {
                        'Authorization': f'Bearer {self.whisper_api_key}'
                    }
                    
                    response = requests.post(
                        self.whisper_api_url,
                        headers=headers,
                        files=files,
                        data=data,
                        timeout=60
                    )
                    response.raise_for_status()
                    
                    result = response.json()
                    return result.get('text', '')
            
            finally:
                # Удаляем временный файл
                os.unlink(temp_path)
        
        except Exception as e:
            logger.error(f"Whisper API ошибка: {e}")
            return self._fallback_transcription()
    
    def _fallback_transcription(self) -> str:
        """Заглушка, если API недоступен"""
        return "[Голосовое сообщение — распознавание временно недоступно. Пожалуйста, продублируйте текстом.]"