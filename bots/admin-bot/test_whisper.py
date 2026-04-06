import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv('WHISPER_API_KEY')
print(f"🔑 Ключ: {api_key[:20] if api_key else 'НЕ НАЙДЕН'}...")

if api_key:
    client = OpenAI(api_key=api_key)
    
    try:
        # Простой тест соединения
        models = client.models.list()
        print(f"✅ API работает! Доступно моделей: {len(models.data)}")
    except Exception as e:
        print(f"❌ Ошибка API: {e}")