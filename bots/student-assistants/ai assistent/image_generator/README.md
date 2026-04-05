## Image Generator Bot

Простой бот‑генератор изображений: принимает текстовое описание в Telegram и возвращает сгенерированное изображение (DALL‑E / Image Generation).

### Установка

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r image_generator/requirements.txt
```

### Настройка окружения

В корне проекта создайте `.env`:

```bash
TELEGRAM_BOT_TOKEN_IMAGE=токен_вашего_бота_для_генератора_изображений
OPENAI_API_KEY=ваш_openai_api_key
```

Опционально:

```bash
# OPENAI_API_BASE=https://api.openai.com/v1
# OPENAI_IMAGE_MODEL=gpt-image-1
```

### Запуск

```bash
python -m image_generator.main
```

Далее отправляйте боту текстовые описания — он будет присылать сгенерированные картинки.


