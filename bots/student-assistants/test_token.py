import os
from dotenv import load_dotenv
from openai import OpenAI

# Загружаем переменные из .env
load_dotenv()

# Получаем ключ и убираем лишние пробелы
key = os.getenv("OPENAI_API_KEY", "").strip()

print(f"🔑 Ключ начинается с: {key[:15]}...")
print(f"📏 Длина: {len(key)} символов")

if len(key) < 20:
    print("❌ Ключ слишком короткий — проверь .env!")
    exit()

# Пробуем запрос
client = OpenAI(api_key=key)
try:
    models = client.models.list()
    print("✅ ТОКЕН РАБОТАЕТ!")
    print(f"📦 Моделей доступно: {len(models.data)}")
except Exception as e:
    print(f"❌ Ошибка: {type(e).__name__}: {e}")
