"""Контекст-процессоры: данные, доступные во всех шаблонах.

sidebar   — популярные теги и лучшие пользователи (из redis, с fallback в БД);
frontend  — адрес websocket centrifugo.
"""

from django.conf import settings

from .sidebar import get_best_members, get_popular_tags


def sidebar(request):
    """Правая колонка. Данные берутся из кеша, при промахе — из БД."""
    return {
        'popular_tags': get_popular_tags(),
        'best_members': get_best_members(),
    }


def frontend(request):
    return {
        'centrifugo_ws_url': settings.CENTRIFUGO_WS_URL,
    }
