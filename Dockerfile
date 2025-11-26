FROM python:3.12-slim

WORKDIR /app

# Копируем файлы зависимостей
COPY pyproject.toml .

# Устанавливаем зависимости
RUN pip install --no-cache-dir .

# Копируем все файлы приложения
COPY . .

# Создаем директорию для базы данных
RUN mkdir -p /app/data

# Открываем порт
EXPOSE 8000

# Запускаем приложение
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
