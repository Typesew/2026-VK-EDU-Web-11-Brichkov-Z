FROM python:3.12-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY requirements.txt .

RUN uv pip install --no-cache-dir --system -r requirements.txt

COPY web-edu .

CMD [ "python", "manage.py", "runserver", "0.0.0.0:8001"]