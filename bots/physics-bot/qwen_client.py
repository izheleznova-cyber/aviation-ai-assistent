import os, logging, base64
from typing import List
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

API_KEY = os.getenv("OPENAI_API_KEY")
API_BASE = os.getenv("OPENAI_API_BASE", "https://openrouter.ai/api/v1")
MODEL_NAME = os.getenv("OPENAI_MODEL", "qwen/qwen-2.5-vl-72b-instruct")

client = OpenAI(
    api_key=API_KEY,
    base_url=API_BASE,
    timeout=180,
    default_headers={"HTTP-Referer": "https://physics-bot.local", "X-Title": "Physics Lab Grader"}
)

# 🔥 НОВЫЙ ПРОМПТ с 16 критериями (100 баллов)
PHYSICS_CHECKER_PROMPT = """Ты — эксперт преподаватель физики для авиационной академии.
Проверь лабораторный отчёт по фото СТРОГО по критериям:

📋 КРИТЕРИИ ОЦЕНКИ (всего 100 баллов):
[5] 1. НАЗВАНИЕ работы — чётко указано
[5] 2. ЦЕЛЬ работы — сформулирована ясно
[5] 3. СХЕМА установки — рисунок/описание
[5] 4. ОБОРУДОВАНИЕ — список с характеристиками
[5] 5. ТЕОРИЯ — суть + расчётные формулы
[10] 6. ТАБЛИЦА данных — измеренные/расчётные величины, единицы, стандартная запись (1.23×10⁻³)
[10] 7. ПОГРЕШНОСТЬ — доверительный интервал, коэффициент Стьюдента
[5] 8. СРАВНЕНИЕ — с эталонным/табличным значением
[5] 9. ВКЛАД ПОГРЕШНОСТЕЙ — какие источники доминируют
[10] 10. ВЫВОД по цели — обоснование результатов
[5] 11. УЛУЧШЕНИЯ — как улучшить эксперимент
[5] 12. АВИАЦИЯ — применимость результатов в авиации
[10] 13. ГРАФИК — анализ зависимости
[5] 14. ОСИ ГРАФИКА — подписи + единицы измерения
[5] 15. АППРОКСИМАЦИЯ — математическая модель зависимости
[5] 16. АНГЛИЙСКИЙ — технический язык, терминология

📊 ФОРМАТ ОТВЕТА (СТРОГО):
=== ОТЧЁТ ===
НАЗВАНИЕ: [точное название из отчёта]
ОБЩАЯ_ОЦЕНКА: [0-100]
СТАТУС: [PASS/REVISION/FAIL]

=== ДЕТАЛИ ===
1_Название: [0-5]
2_Цель: [0-5]
3_Схема: [0-5]
4_Оборудование: [0-5]
5_Теория: [0-5]
6_Таблица: [0-10]
7_Погрешность: [0-10]
8_Сравнение: [0-5]
9_Вклад_погрешностей: [0-5]
10_Вывод_по_цели: [0-10]
11_Улучшения: [0-5]
12_Авиация: [0-5]
13_График: [0-10]
14_Оси_графика: [0-5]
15_Аппроксимация: [0-5]
16_Английский: [0-5]

=== КОММЕНТАРИИ ===
СИЛЬНЫЕ: [2-3 пункта, кратко]
СЛАБЫЕ: [2-3 пункта с рекомендациями]
ИТОГ: [1 предложение]

Отвечай на русском, но оценивай английский язык в работе."""

def check_lab_report(photos: list, prompt: str = None, model: str = None) -> dict:
    """Анализ лабораторной работы с фото"""
    prompt = prompt or PHYSICS_CHECKER_PROMPT
    model = model or MODEL_NAME
    
    try:
        import base64
        
        # Формируем content
        content_parts = [{"type": "text", "text": f"{prompt}\n\nСтраниц: {len(photos)}"}]
        
        for i, photo_bytes in enumerate(photos[:10]):  # Макс 10 фото
            try:
                # Кодируем в base64
                base64_image = base64.b64encode(photo_bytes).decode('utf-8')
                
                # ✅ ПРАВИЛЬНЫЙ формат URL для OpenRouter
                image_url = f"data:image/jpeg;base64,{base64_image}"
                
                content_parts.append({
                    "type": "image_url",
                    "image_url": {"url": image_url}
                })
                
                logger.info(f"📸 Фото {i+1} добавлено ({len(photo_bytes)} байт)")
                
            except Exception as e:
                logger.error(f"❌ Ошибка кодирования фото {i+1}: {str(e)[:100]}")
                continue
        
        if len(content_parts) <= 1:
            return {"success": False, "text": "Нет валидных фото", "error": "No images"}
        
        logger.info(f"📤 Отправка {len(photos)} фото в {model}")
        
        # Отправляем запрос
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": content_parts}],
            temperature=0.2,
            max_tokens=1500
        )
        
        result_text = response.choices[0].message.content.strip()
        logger.info(f"✅ Ответ Qwen получен ({len(result_text)} символов)")
        
        return {
            "success": True,
            "text": result_text,
            "model": model
        }
        
    except Exception as e:
        error_short = str(e)[:200]
        logger.error(f"❌ API ошибка: {error_short}...")
        return {
            "success": False,
            "text": "Ошибка проверки",
            "error": "short"
        }