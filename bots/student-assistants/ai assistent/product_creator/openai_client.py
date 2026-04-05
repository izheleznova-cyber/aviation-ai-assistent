import logging

from openai import AsyncOpenAI

from config import settings


logger = logging.getLogger(__name__)


def _build_client() -> AsyncOpenAI:
    """Создаёт клиент OpenAI с настройками из config."""
    if settings.openai_api_base:
        return AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_api_base
        )
    return AsyncOpenAI(api_key=settings.openai_api_key)


# Инициализация клиента при импорте модуля
client = _build_client()


async def get_ai_response(user_message: str) -> dict:
    """
    Получает ответ от AI.
    Возвращает dict: {'text': str, 'prompt_tokens': int, 'completion_tokens': int, 'total_tokens': int}
    """
    logger.info("student_helper: запрос к AI, вопрос=%r", user_message[:200])
    
    try:
        response = await client.chat.completions.create(
            model=settings.gpt_model,
            messages=[
                {"role": "system", "content": settings.system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.7,
            max_tokens=1500,  # ← Больше места для законченных ответов
        )
        
        answer = response.choices[0].message.content or ""
        
          
        # Увеличь max_tokens:
        max_tokens=2000,
        
        usage = response.usage
        
        result = {
            "text": answer,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens
        }
        
        logger.info("student_helper: ответ получен, токенов=%d", result['total_tokens'])
        return result
        
    except Exception as e:
        logger.error("student_helper: ошибка AI API: %s", e)
        return {
            "text": "😕 Произошла ошибка при обработке запроса.\n\nПопробуй ещё раз!",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }

async def analyze_image(image_data: bytes, question: str = "Что на этом изображении?") -> dict:
    """
    Анализирует изображение с помощью GPT-4o Vision.
    image_data: байты изображения
    question: вопрос пользователя о картинке
    """
    import base64
    
    logger.info("student_helper: анализ изображения, вопрос=%r", question[:100])
    
    try:
        # Кодируем в base64
        base64_image = base64.b64encode(image_data).decode('utf-8')
        
        response = await client.chat.completions.create(
            model="gpt-4o",  # Только gpt-4o поддерживает vision!
            messages=[
                {"role": "system", "content": "Ты помогаешь студентам с программированием. Объясняй ошибки на скриншотах подробно и дружелюбно."},
                {"role": "user", "content": [
                    {"type": "text", "text": question},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                ]}
            ],
            max_tokens=2000, # Скриншоты часто требуют развёрнутого ответа
        )
        
        answer = response.choices[0].message.content or ""
        usage = response.usage
        
        result = {
            "text": answer,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens
        }
        
        logger.info("student_helper: анализ завершён, токенов=%d", result['total_tokens'])
        return result
        
    except Exception as e:
        logger.error("student_helper: ошибка анализа изображения: %s", e)
        return {
            "text": "😕 Не удалось проанализировать изображение. Попробуй ещё раз или отправь текст ошибки!",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }

async def transcribe_voice(audio_data: bytes) -> dict:
    """
    Распознаёт голосовое сообщение через Whisper API.
    audio_data: байты аудиофайла (OGG/MP3)
    """
    import io
    
    logger.info("student_helper: транскрипция голоса...")
    
    try:
        # Whisper принимает файл-подобный объект
        audio_file = io.BytesIO(audio_data)
        audio_file.name = "voice.ogg"  # Важно для API
        
        transcription = await client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language="ru"  # Подсказываем, что говорим по-русски
        )
        
        text = transcription.text.strip()
        
        logger.info("student_helper: транскрипция готова: %r", text[:100])
        
        return {
            "text": text,
            "success": True
        }
        
    except Exception as e:
        logger.error("student_helper: ошибка Whisper: %s", e)
        return {
            "text": "",
            "success": False,
            "error": str(e)
        }