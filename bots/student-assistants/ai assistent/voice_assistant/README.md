## Voice Assistant Bot

Простой голосовой ассистент для Telegram: принимает голосовые сообщения, распознаёт их (STT), генерирует ответ с помощью GPT и отправляет его голосом (TTS).

### Установка

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r voice_assistant/requirements.txt
```

### Настройка окружения

В корне проекта создайте `.env`:

```bash
TELEGRAM_BOT_TOKEN_VOICE=токен_вашего_бота_для_голосового_ассистента
OPENAI_API_KEY=ваш_openai_api_key
```

При необходимости вы можете переопределить модели:

```bash
# OPENAI_API_BASE=https://api.openai.com/v1
# OPENAI_GPT_MODEL=gpt-4o-mini
# OPENAI_TTS_MODEL=gpt-4o-mini-tts
# OPENAI_STT_MODEL=whisper-1
# OPENAI_TTS_VOICE=alloy
```

### Запуск

```bash
python -m voice_assistant.main
```

В Telegram отправьте боту `/start`, затем голосовое сообщение — в ответ получите распознанный текст и голосовой ответ.


