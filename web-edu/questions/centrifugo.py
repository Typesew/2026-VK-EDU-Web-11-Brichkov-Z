"""Работа с сервером Centrifugo (ТЗ 5 ДЗ5).

Две разные вещи:
  * connection_token() — JWT, который получает браузер, чтобы подключиться
    к centrifugo по websocket;
  * publish() — отправка сообщения с бэкенда через HTTP API centrifugo.

Секреты (API-ключ и секрет токена) лежат в конфиге проекта (.env), а не в коде.
"""

import time
import uuid

import jwt
import requests
from django.conf import settings


def connection_token(user):
    """Connection-токен для подключения к centrifugo.

    Подписка (subscription-токен) не нужна: в конфиге centrifugo namespace
    разрешает клиентам подписываться самостоятельно.
    """
    now = int(time.time())
    subject = f'user-{user.pk}' if user.is_authenticated else f'guest-{uuid.uuid4().hex[:12]}'

    payload = {
        'sub': subject,
        'iat': now,
        'exp': now + settings.CENTRIFUGO_TOKEN_TTL,
    }
    return jwt.encode(payload, settings.CENTRIFUGO_TOKEN_SECRET, algorithm='HS256')


def question_channel(question_id):
    """Канал, в котором живут обновления конкретного вопроса."""
    return f'{settings.CENTRIFUGO_CHANNEL_PREFIX}:question_{question_id}'


def publish(channel, data):
    """Публикует сообщение в канал через HTTP API centrifugo."""
    response = requests.post(
        f'{settings.CENTRIFUGO_API_URL}/publish',
        json={'channel': channel, 'data': data},
        headers={'X-API-Key': settings.CENTRIFUGO_API_KEY},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()
