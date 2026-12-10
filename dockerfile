# AskMe — образ приложения
FROM python:3.12-slim

WORKDIR /app

# uv — быстрый установщик пакетов
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# зависимости ставим отдельным слоем, чтобы кэш не сбрасывался
# при изменении кода
COPY requirements.txt .
RUN uv pip install --no-cache-dir --system -r requirements.txt

# код проекта (при запуске через compose перекрывается volume'ом ./web-edu)
COPY web-edu .

EXPOSE 8001

# миграции применяются при старте, затем поднимается dev-сервер;
# БД при этом уже готова — за это отвечает healthcheck сервиса db
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py runserver 0.0.0.0:8001"]
