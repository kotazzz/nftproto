# Quick Start Guide

## Установка зависимостей

```bash
# Используя uv (рекомендуется)
uv sync

# Или pip
pip install aiogram aiohttp beautifulsoup4 fastapi uvicorn python-dotenv
```

## Первый запуск

1. Создайте `.env` файл:
```env
BOT_TOKEN=your_bot_token_from_botfather
API_URL=https://your-domain.com
```

2. Запустите API сервер:
```bash
python main.py
```

3. В другом терминале запустите бота:
```bash
python bot.py
```

## Тестирование

1. Откройте бота в Telegram
2. Отправьте команду `/start`
3. Отправьте ссылку на подарок: `https://t.me/nft/JellyBunny-82856`
4. Бот добавит подарок в базу данных
5. Нажмите кнопку "👀 Посмотреть коллекцию" чтобы увидеть ваши подарки

## Структура файлов

- `bot.py` - Telegram бот
- `main.py` - FastAPI API
- `database.py` - SQLite база данных
- `parser.py` - Парсер ссылок
- `gifts.db` - База данных (создается автоматически)
- `templates/index.html` - Web App интерфейс
- `static/styles.css` - Стили

## Возможности

✅ Автоматический парсинг ссылок на подарки Telegram
✅ Сохранение подарков в SQLite базу данных
✅ Web App для просмотра коллекции
✅ Фильтрация по категориям
✅ Автоматическое определение редкости и стоимости
✅ Поддержка уникальных и обычных подарков
